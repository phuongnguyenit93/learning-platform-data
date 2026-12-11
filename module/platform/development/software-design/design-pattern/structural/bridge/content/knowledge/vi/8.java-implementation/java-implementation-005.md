# Tổ chức package cho API cấp cao, hợp đồng triển khai và backend cụ thể

Khi hiện thực mẫu **Bridge (Cầu nối)** trong Java, cách tổ chức package giúp giữ ranh giới giữa phần API cấp cao, hợp đồng Implementor và các backend cụ thể. Nếu các lớp được đặt lẫn lộn hoặc package API tham chiếu trực tiếp đến TV, radio hay thư viện phần cứng, sự tách biệt mà Bridge tạo ra sẽ nhanh chóng bị phá vỡ.

Một cấu trúc dễ mở rộng thường có ba vùng chính:

- **API / abstraction:** các lớp điều khiển và hành vi cấp cao mà Client sử dụng.
- **Contract / SPI:** các interface mô tả khả năng nền tảng mà abstraction cần.
- **Backend:** các lớp cụ thể hiện thực contract cho từng thiết bị, nền tảng hoặc dịch vụ.

Một vùng khởi tạo ứng dụng (composition root) kết nối các phần này. Nó biết backend nào được chọn và tạo đúng abstraction tương ứng. Client chỉ phụ thuộc vào API cấp cao.

## 1. Cấu trúc package đề xuất

Với ví dụ điều khiển TV và radio, có thể tổ chức source tree như sau:

```text
src/main/java/
└── com/example/bridge/
    ├── api/
    │   ├── RemoteControl.java
    │   ├── BasicRemote.java
    │   ├── TelevisionRemote.java
    │   └── RadioRemote.java
    ├── spi/
    │   ├── Device.java
    │   ├── TelevisionDevice.java
    │   └── RadioDevice.java
    ├── backend/
    │   ├── television/
    │   │   └── Television.java
    │   └── radio/
    │       └── Radio.java
    ├── bootstrap/
    │   ├── RemoteFactory.java
    │   └── Application.java
    └── client/
        └── DeviceClient.java
```

Tên package có thể thay đổi theo quy ước của dự án. Điều quan trọng là hướng phụ thuộc:

```mermaid
flowchart TD
    C[Client] --> A[API / Abstraction]
    A --> S[Contract / SPI]
    BT[Television Backend] --> S
    BR[Radio Backend] --> S
    BOOT[Bootstrap / Composition Root] --> A
    BOOT --> S
    BOOT --> BT
    BOOT --> BR
```

`api` biết các interface trong `spi` để ủy quyền. Backend chỉ cần biết contract mà nó hiện thực. `bootstrap` là nơi duy nhất cần biết cả API lẫn các backend cụ thể để ghép chúng. `client` chỉ gọi API. Nhờ đó, thêm một backend mới không buộc Client phải import package của backend đó.

## 2. Đặt Implementor contract trong package riêng

Package `spi` chứa các interface ổn định mà abstraction cần. `Device` mô tả khả năng chung; các interface chuyên biệt mở rộng contract khi một loại thiết bị có thêm khả năng riêng.

Tệp `spi/Device.java`:

```java
package com.example.bridge.spi;

public interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int percent);
}
```

Tệp `spi/TelevisionDevice.java`:

```java
package com.example.bridge.spi;

public interface TelevisionDevice extends Device {
    int channel();
    void selectChannel(int channel);
}
```

Tệp `spi/RadioDevice.java`:

```java
package com.example.bridge.spi;

public interface RadioDevice extends Device {
    double frequencyMHz();
    void tune(double frequencyMHz);
}
```

Ba interface này không chứa tên lớp TV hoặc radio cụ thể. Chúng mô tả những gì một thiết bị có thể làm và ngữ nghĩa mà bên sử dụng có thể trông đợi. Nếu sau này có một radio của nhà sản xuất khác, lớp mới chỉ cần hiện thực `RadioDevice`.

Chỉ đưa một capability vào contract chung khi mọi implementor của contract đó có thể cam kết cùng hành vi. Các thao tác riêng như chọn kênh truyền hình hoặc dò tần số nên thuộc interface chuyên biệt, tránh buộc lớp không hỗ trợ phải tạo phương thức giả.

## 3. Tổ chức API cấp cao trong package api

Package `api` chứa Abstraction và các Refined Abstraction. Chúng được thiết kế theo nhu cầu của Client, không theo API của một backend cụ thể.

Tệp `api/RemoteControl.java`:

```java
package com.example.bridge.api;

import com.example.bridge.spi.Device;
import java.util.Objects;

public abstract class RemoteControl<D extends Device> {
    private final D device;

    protected RemoteControl(D device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public final void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public final void volumeUp() {
        device.setVolume(device.volume() + 5);
    }

    public final void volumeDown() {
        device.setVolume(device.volume() - 5);
    }

    protected final D device() {
        return device;
    }
}
```

Tệp `api/BasicRemote.java`:

```java
package com.example.bridge.api;

import com.example.bridge.spi.Device;

public final class BasicRemote extends RemoteControl<Device> {
    public BasicRemote(Device device) {
        super(device);
    }
}
```

Tệp `api/TelevisionRemote.java`:

```java
package com.example.bridge.api;

import com.example.bridge.spi.TelevisionDevice;

public final class TelevisionRemote extends RemoteControl<TelevisionDevice> {
    public TelevisionRemote(TelevisionDevice device) {
        super(device);
    }

    public void nextChannel() {
        int current = device().channel();
        device().selectChannel(current >= 999 ? 1 : current + 1);
    }
}
```

Tệp `api/RadioRemote.java`:

```java
package com.example.bridge.api;

import com.example.bridge.spi.RadioDevice;

public final class RadioRemote extends RemoteControl<RadioDevice> {
    public RadioRemote(RadioDevice device) {
        super(device);
    }

    public void nextStation() {
        double next = Math.round(
                (device().frequencyMHz() + 0.1) * 10.0) / 10.0;
        device().tune(next > 108.0 ? 87.5 : next);
    }
}
```

`RemoteControl` chỉ biết `Device`. `TelevisionRemote` yêu cầu `TelevisionDevice`, còn `RadioRemote` yêu cầu `RadioDevice`. Generic bound làm rõ loại implementor cần thiết ngay trong chữ ký constructor, để ghép sai capability sẽ bị phát hiện khi biên dịch.

API không import `com.example.bridge.backend.television.Television` hoặc `com.example.bridge.backend.radio.Radio`. Đây là nguyên tắc quan trọng: abstraction biết hợp đồng, không biết lớp thực thi.

## 4. Đặt mỗi backend cụ thể trong package riêng

Package backend chứa mã giao tiếp với thiết bị, thư viện hoặc nền tảng cụ thể. Các lớp này hiện thực contract trong `spi` và giữ trạng thái riêng.

Tệp `backend/television/Television.java`:

```java
package com.example.bridge.backend.television;

import com.example.bridge.spi.TelevisionDevice;

public final class Television implements TelevisionDevice {
    private boolean enabled;
    private int volume = 25;
    private int channel = 5;

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public void enable() {
        enabled = true;
    }

    @Override
    public void disable() {
        enabled = false;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int percent) {
        volume = Math.max(0, Math.min(100, percent));
    }

    @Override
    public int channel() {
        return channel;
    }

    @Override
    public void selectChannel(int channel) {
        if (channel < 1 || channel > 999) {
            throw new IllegalArgumentException("Invalid TV channel");
        }
        this.channel = channel;
    }
}
```

Tệp `backend/radio/Radio.java`:

```java
package com.example.bridge.backend.radio;

import com.example.bridge.spi.RadioDevice;

public final class Radio implements RadioDevice {
    private boolean enabled;
    private int volume = 12;
    private double frequencyMHz = 99.5;

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public void enable() {
        enabled = true;
    }

    @Override
    public void disable() {
        enabled = false;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int percent) {
        volume = Math.max(0, Math.min(100, percent));
    }

    @Override
    public double frequencyMHz() {
        return frequencyMHz;
    }

    @Override
    public void tune(double frequencyMHz) {
        if (!Double.isFinite(frequencyMHz)
                || frequencyMHz < 87.5 || frequencyMHz > 108.0) {
            throw new IllegalArgumentException("Invalid FM frequency");
        }
        this.frequencyMHz = frequencyMHz;
    }
}
```

Các lớp backend có thể dùng thư viện của nhà sản xuất, giao thức mạng hoặc driver riêng. Nếu một thư viện có API không tương thích với `Device`, hãy đặt adapter trong package backend để chuyển đổi API đó sang contract chung. Đừng để kiểu của thư viện ngoài xuất hiện trong package `api` hoặc `spi` nếu không thực sự cần.

## 5. Ghép các package tại composition root

Package `bootstrap` là điểm lắp ghép đối tượng. Đây là nơi ứng dụng biết cả API, contract và backend cụ thể. Một factory có thể tạo remote cùng thiết bị phù hợp.

Tệp `bootstrap/RemoteFactory.java`:

```java
package com.example.bridge.bootstrap;

import com.example.bridge.api.RadioRemote;
import com.example.bridge.api.RemoteControl;
import com.example.bridge.api.TelevisionRemote;
import com.example.bridge.backend.radio.Radio;
import com.example.bridge.backend.television.Television;
import com.example.bridge.spi.Device;

public final class RemoteFactory {
    private RemoteFactory() {
    }

    public static RemoteControl<? extends Device> create(String kind) {
        return switch (kind.toLowerCase(java.util.Locale.ROOT)) {
            case "tv" -> new TelevisionRemote(new Television());
            case "radio" -> new RadioRemote(new Radio());
            default -> throw new IllegalArgumentException(
                    "Unsupported device: " + kind);
        };
    }
}
```

Ví dụ dùng switch expression yêu cầu Java 14 trở lên. Nếu dự án dùng Java 8 hoặc 11, thay bằng câu lệnh `switch` thông thường và trả về đối tượng trong từng nhánh.

Tệp `client/DeviceClient.java`:

```java
package com.example.bridge.client;

import com.example.bridge.api.RemoteControl;

public final class DeviceClient {
    private DeviceClient() {
    }

    public static void operate(RemoteControl<?> remote) {
        remote.power();
        remote.volumeUp();
    }
}
```

Tệp `bootstrap/Application.java`:

```java
package com.example.bridge.bootstrap;

import com.example.bridge.api.RemoteControl;
import com.example.bridge.client.DeviceClient;
import com.example.bridge.spi.Device;

public final class Application {
    public static void main(String[] args) {
        String kind = args.length == 0 ? "tv" : args[0];
        RemoteControl<? extends Device> remote =
                RemoteFactory.create(kind);

        DeviceClient.operate(remote);
    }
}
```

Client chỉ import `RemoteControl`. Nó không import `Television`, `Radio`, `RemoteFactory` hoặc package backend. Factory chịu trách nhiệm chọn tổ hợp cụ thể; khi thay lựa chọn từ TV sang radio, lời gọi `DeviceClient.operate(remote)` vẫn giữ nguyên.

## 6. Hiểu hướng phụ thuộc giữa các package

Có thể tóm tắt quyền biết của từng package như sau:

| Package | Được biết | Không nên biết |
|---|---|---|
| `api` | Contract trong `spi` | Lớp backend, driver và API nhà sản xuất |
| `spi` | Kiểu dữ liệu và hành vi hợp đồng | Abstraction và backend cụ thể |
| `backend.television` | Contract và thư viện TV cần thiết | Client và chính sách cấp cao |
| `backend.radio` | Contract và thư viện radio cần thiết | Client và chính sách cấp cao |
| `bootstrap` | API, contract và backend được đăng ký | Không nên chứa logic vận hành thiết bị |
| `client` | API cấp cao | Contract chi tiết và lớp backend |

Mũi tên phụ thuộc nên hướng về những hợp đồng ổn định. `api` và backend cùng phụ thuộc vào `spi`, nhưng backend không phụ thuộc vào `api`. Điều này giúp thay backend mà không phải thay lớp điều khiển.

Trong một dự án Maven hoặc Gradle đơn module, các package có thể nằm trong cùng một module Java. Khi hệ thống lớn hơn, có thể tách thành các module riêng như `bridge-contract`, `bridge-api`, `bridge-backend-tv`, `bridge-backend-radio` và `bridge-app`. Khi tách module, cần khai báo dependency theo cùng hướng và chỉ export những package cần được module khác sử dụng.

## 7. Chọn package và visibility phù hợp

Java có bốn mức truy cập chính: `private`, package-private (không ghi modifier), `protected` và `public`. Hãy dùng mức truy cập nhỏ nhất đáp ứng nhu cầu:

- Trường trạng thái trong Concrete Implementor thường là `private`.
- Interface contract được backend và API ở package khác sử dụng thường cần `public`.
- Lớp API được Client sử dụng cần `public`.
- Constructor của Abstraction cơ sở thường là `protected` để lớp refined tạo được đối tượng qua kế thừa.
- Hàm trợ giúp nội bộ chỉ dùng trong một package có thể để package-private.
- Factory có thể là `public` nếu composition root ở package hoặc module khác cần gọi nó.

Đừng biến mọi lớp thành `public` chỉ để tiện truy cập. Nếu một lớp backend chỉ được khởi tạo bởi factory cùng module, hãy cân nhắc thu hẹp khả năng truy cập và thiết kế điểm tạo đối tượng phù hợp. Tuy nhiên, lớp provider được framework hoặc `ServiceLoader` nạp thường phải đáp ứng các quy tắc visibility và constructor của cơ chế đó.

## 8. Tách module Java khi dự án cần ranh giới triển khai rõ hơn

Package phân chia mã nguồn trong một module; Java Platform Module System (JPMS) có thể tạo ranh giới phụ thuộc và export ở cấp module. Một cách chia module tham khảo:

```text
bridge-contract
    exports com.example.bridge.spi

bridge-api
    requires bridge-contract
    exports com.example.bridge.api

bridge-backend-tv
    requires bridge-contract

bridge-backend-radio
    requires bridge-contract

bridge-app
    requires bridge-api
    requires bridge-contract
    requires bridge-backend-tv
    requires bridge-backend-radio
```

Đây là sơ đồ dependency khái niệm, không phải nội dung `module-info.java` hoàn chỉnh cho mọi cách triển khai. Nếu backend được nạp bằng `ServiceLoader`, hãy định nghĩa provider interface trong contract, khai báo `uses` ở module tiêu thụ và `provides ... with ...` ở module backend. Nếu bootstrap khởi tạo lớp backend trực tiếp, module ứng dụng cần quyền truy cập package chứa lớp đó.

Không cần tách module chỉ vì có nhiều package. Hãy bắt đầu với package rõ ràng trong một module; tách module khi cần quản lý version, triển khai backend độc lập, giới hạn export hoặc kiểm soát dependency ở mức build.

## 9. Thêm backend thứ ba mà không sửa Client

Giả sử cần hỗ trợ một TV của nhà sản xuất khác. Nếu nó có thể đáp ứng `TelevisionDevice`, ta thêm package `backend.television.vendorx` và một lớp `VendorXTelevision`. Lớp mới hiện thực contract, giữ trạng thái riêng và chuyển lời gọi sang SDK của nhà sản xuất.

Sau đó, thêm lựa chọn tạo lớp vào factory hoặc đăng ký provider mới. Các phần còn lại vẫn sử dụng `TelevisionRemote` và `DeviceClient`. Nếu API SDK không khớp, adapter nằm cùng package backend sẽ chuyển đổi API đó.

Nếu backend thứ ba chỉ hỗ trợ bật/tắt mà không có âm lượng, nó không nên giả vờ triển khai `Device` nếu `Device` bắt buộc có âm lượng. Khi đó, hãy rà soát lại contract chung: có thể cần tách `PowerSwitch` và `AdjustableVolume` thành các capability riêng, rồi để các abstraction chỉ yêu cầu capability cần thiết. Contract phải phản ánh khả năng thật của các backend, không chỉ sự tiện lợi của một implementation hiện có.

## 10. Lỗi thường gặp khi tổ chức package

**Đặt mọi lớp trong một package.** Khi API, contract, factory và backend nằm lẫn nhau, dependency dễ phát triển theo mọi hướng và việc tìm trách nhiệm trở nên khó khăn. Hãy phân nhóm theo vai trò và lý do thay đổi.

**Để package API import backend cụ thể.** Nếu `RemoteControl` import `Television`, việc thay TV bằng radio hoặc backend khác sẽ buộc sửa API. Hãy để API chỉ tham chiếu SPI.

**Để backend import Client.** Backend nên hiện thực contract, không biết ai sẽ sử dụng nó. Dependency ngược làm backend khó tái sử dụng và kiểm thử.

**Đưa factory vào package API.** Nếu factory phải import mọi backend để khởi tạo chúng, package API sẽ phụ thuộc vào các lớp cụ thể. Đặt factory ở composition root hoặc module ứng dụng.

**Dùng contract như một bản sao của backend.** Interface SPI không nên phản chiếu toàn bộ API của thư viện nhà sản xuất. Nó chỉ công bố thao tác mà abstraction thực sự cần.

**Tách package quá sớm thành nhiều module.** Module bổ sung chi phí cấu hình và version. Trước hết hãy tạo package và hướng phụ thuộc rõ ràng; chỉ tách module khi có nhu cầu vận hành hoặc đóng gói cụ thể.

## 11. Checklist review cấu trúc Java

- Package API chỉ phụ thuộc vào contract ổn định.
- Package backend hiện thực contract và không phụ thuộc Client.
- Mỗi backend cụ thể nằm trong vùng package có trách nhiệm rõ ràng.
- Factory hoặc composition root là nơi ghép abstraction với backend.
- Client chỉ import API cấp cao.
- Interface SPI không chứa chi tiết của thư viện hoặc lớp nhà sản xuất.
- Visibility của lớp, constructor và trường được giới hạn phù hợp.
- Khi thêm backend, không phải sửa logic nghiệp vụ trong Client.

## Kết luận

Tổ chức Java cho Bridge nên làm rõ ba vùng: API cấp cao, Implementor contract và backend cụ thể. API ủy quyền qua contract; backend hiện thực contract; composition root biết các lớp cụ thể và ghép chúng lại; Client chỉ dùng API. Phân chia package theo hướng phụ thuộc này giúp thay hoặc bổ sung backend mà không kéo chi tiết triển khai vào phần nghiệp vụ, đồng thời tạo nền tảng để tách module khi dự án thực sự cần.
