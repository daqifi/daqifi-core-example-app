using System.Runtime.CompilerServices;
using Daqifi.Core.Channel;
using Daqifi.Core.Device;

namespace Daqifi.Core.Cli;

/// <summary>
/// Reads a live stream as rows: all values that the device took at the same moment are one row.
/// </summary>
/// <param name="device">The device that streams.</param>
/// <param name="limit">End after this many rows, or 0 for no limit.</param>
internal sealed class LiveRows(ILiveSampleSource device, int limit)
{
    /// <summary>How many rows came so far.</summary>
    public int Count { get; private set; }

    /// <summary>
    /// The rows, until <paramref name="stop"/> is cancelled or the limit is reached. A lost connection
    /// throws, so that a cut recording doesn't look like a complete one.
    /// </summary>
    public async IAsyncEnumerable<IReadOnlyList<LiveSample>> ReadAsync(
        [EnumeratorCancellation] CancellationToken stop)
    {
        var row = new List<LiveSample>();
        await using var samples = device.StreamSamplesAsync(cancellationToken: stop).GetAsyncEnumerator(stop);

        while (await MoveNextUnlessStoppedAsync(samples))
        {
            var sample = samples.Current;

            // The device can send its analog and its digital inputs in two messages with the same time.
            if (row.Count > 0 && row[0].Sample.DeviceTimestamp != sample.Sample.DeviceTimestamp)
            {
                Count++;
                yield return row;
                if (Count == limit)
                {
                    yield break;
                }

                row = [];
            }

            row.Add(sample);
        }

        if (row.Count > 0)
        {
            Count++;
            yield return row;
        }
    }

    /// <summary>The same samples without the grouping, for an exporter that makes its own rows.</summary>
    public async IAsyncEnumerable<LiveSample> ReadSamplesAsync([EnumeratorCancellation] CancellationToken stop)
    {
        await foreach (var row in ReadAsync(stop))
        {
            foreach (var sample in row)
            {
                yield return sample;
            }
        }
    }

    /// <summary>Takes the cancelled stream for its end. The values that came before it were all read.</summary>
    private static async ValueTask<bool> MoveNextUnlessStoppedAsync(IAsyncEnumerator<LiveSample> samples)
    {
        try
        {
            return await samples.MoveNextAsync();
        }
        catch (OperationCanceledException)
        {
            return false;
        }
    }
}
