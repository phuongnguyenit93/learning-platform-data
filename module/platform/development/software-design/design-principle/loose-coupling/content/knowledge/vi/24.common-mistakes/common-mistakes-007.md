# Đưa mọi phần dùng chung vào một thư viện lớn

Một thư viện dùng chung giúp nhiều module tái sử dụng code, nhưng việc đưa mọi thứ được dùng từ hai nơi trở lên vào một package lớn thường tạo ra một điểm phụ thuộc tập trung. Package có thể bắt đầu bằng vài kiểu dữ liệu và tiện ích nhỏ, rồi dần chứa DTO, domain model, database entity, HTTP helper, logger, validation, enum, client SDK và các hàm không liên quan.

Khi đó, nhiều module phải phụ thuộc vào cùng một thư viện dù chúng chỉ cần một phần rất nhỏ. Một thay đổi trong một capability có thể buộc các module không liên quan nâng version, sửa code hoặc triển khai lại. Package dùng chung trở thành một nơi chứa nhiều lý do thay đổi và một nguồn coupling lan rộng.

Sai lầm không nằm ở việc tái sử dụng code. Vấn đề là dùng tiêu chí “được nhiều nơi dùng” làm lý do duy nhất để gom các thành phần vào cùng một ranh giới. Một abstraction chỉ nên được chia sẻ khi các consumer thực sự cần cùng một hợp đồng ổn định, có cùng ý nghĩa và có quyền sở hữu rõ ràng.

Bài học này giải thích vì sao một thư viện dùng chung quá lớn làm tăng coupling, cách phân biệt shared library hữu ích với shared dumping ground, cách nhóm package theo capability và ownership, cùng quy trình tách thư viện an toàn mà vẫn giữ được tái sử dụng.

## 1. Nhận diện thư viện dùng chung quá lớn

### 1.1. Một package chứa nhiều loại trách nhiệm

Một thư viện dùng chung có thể phát triển theo cách sau:

~~~text
shared/
  models/
    Customer.ts
    Order.ts
    Payment.ts
    Inventory.ts
  dto/
    ApiRequest.ts
    ApiResponse.ts
    ReportRow.ts
  database/
    BaseEntity.ts
    QueryBuilder.ts
  http/
    HttpClient.ts
    RetryPolicy.ts
  logging/
    Logger.ts
  validation/
    Validation.ts
  utils/
    DateUtils.ts
    StringUtils.ts
  constants/
    Status.ts
    ErrorCodes.ts
~~~

Những thành phần này không nhất thiết cùng thay đổi vì một lý do. Domain model, HTTP transport, database mapping, report DTO và tiện ích chuỗi có vòng đời khác nhau. Đặt chúng trong một package khiến consumer phụ thuộc vào một đơn vị phát hành và tương thích chung.

Một thư viện có nhiều thư mục không tự động là thư viện quá lớn. Điều quan trọng là các thành phần có cùng ngữ nghĩa, ownership, nhịp thay đổi và hợp đồng công khai hay không.

### 1.2. Dấu hiệu trong source code và build graph

Một số dấu hiệu đáng xem xét:

| Dấu hiệu | Rủi ro có thể phát sinh |
|---|---|
| Mọi module đều phụ thuộc vào shared | Không thể thay đổi độc lập các phần dùng chung |
| Consumer import nhiều package con không liên quan | Ranh giới package không phản ánh capability |
| Một thay đổi nhỏ làm nhiều module nâng version | Release coupling tăng |
| Package kéo theo database, HTTP và logging dù consumer chỉ cần type | Dependency graph phình to |
| Shared import ngược lại module nghiệp vụ | Xuất hiện vòng phụ thuộc hoặc ownership mơ hồ |
| Nhiều team cùng sửa một package | Tranh chấp quyền sở hữu và release |
| Có nhiều API chỉ để tương thích với consumer cũ | Package tích lũy lịch sử và khó đơn giản hóa |
| Không thể xóa một helper vì chưa biết consumer nào dùng | Thiếu dependency visibility |
| Package dùng chung chứa cả internal entity và public DTO | Representation nội bộ bị lan ra ngoài |

Các dấu hiệu này cần được xác minh bằng dependency graph, code search, package manifest, lịch sử thay đổi và cách triển khai thực tế.

### 1.3. Shared library trở thành điểm coupling tập trung

Giả sử Checkout, Reporting và Customer Support đều phụ thuộc vào một package Common. Checkout chỉ cần OrderSummary, Reporting cần ReportDateRange, Customer Support cần CustomerContact. Khi package Common nâng major do thay đổi một API HTTP, cả ba module có thể phải xử lý một release dù chỉ một consumer bị ảnh hưởng trực tiếp.

~~~mermaid
flowchart TD
    CHECKOUT[Checkout] --> COMMON[Common Library]
    REPORTING[Reporting] --> COMMON
    SUPPORT[Customer Support] --> COMMON
    COMMON --> HTTP[HTTP Client]
    COMMON --> DB[Database Toolkit]
    COMMON --> DOMAIN[Shared Domain Models]
~~~

Package Common vừa là dependency chung, vừa kéo theo những dependency mà một số consumer không cần. Thay đổi trong Common có thể tác động đến build, version resolution và triển khai của các module khác.

### 1.4. Phân biệt thư viện lớn với thư viện có nhiều chức năng gắn kết

Một package có nhiều API vẫn có thể hợp lý nếu chúng thuộc cùng một capability. Ví dụ, một thư viện xử lý tiền tệ có thể chứa Money, Currency, rounding policy và parser vì chúng cùng bảo vệ một khái niệm domain.

Ngược lại, một package chỉ có vài hàm nhưng gồm HTTP retry, định dạng báo cáo và kiểm tra quyền truy cập vẫn thiếu cohesion.

Đánh giá theo các câu hỏi:

- Các thành phần có cùng một mục đích rõ không?
- Chúng có cùng nhóm consumer không?
- Chúng có cùng owner và chính sách version không?
- Một thay đổi thường có cần cập nhật tất cả thành phần không?
- Consumer có thể chỉ phụ thuộc vào phần cần dùng không?
- Có thể mô tả package bằng một capability hoặc một hợp đồng nhất quán không?

## 2. Vì sao gom mọi phần dùng chung làm tăng coupling?

### 2.1. Tái sử dụng code bị nhầm với tái sử dụng hợp đồng

Hai module cùng cần một kiểu dữ liệu có thể không có cùng ý nghĩa nghiệp vụ.

Ví dụ, Checkout cần địa chỉ giao hàng; Customer Support cần địa chỉ liên hệ; Reporting cần địa chỉ đã chuẩn hóa để nhóm dữ liệu. Ba nơi có thể có field giống nhau nhưng khác quy tắc:

- Địa chỉ giao hàng cần khả năng nhận hàng và hướng dẫn giao.
- Địa chỉ liên hệ có thể không cần người nhận hoặc mã bưu chính.
- Địa chỉ báo cáo có thể chỉ là snapshot tại thời điểm tạo báo cáo.

Nếu dùng một CustomerAddress dùng chung và liên tục thêm field để phục vụ từng consumer, mỗi module sẽ bị ràng buộc vào cùng một schema và cùng nhịp thay đổi.

Sự trùng lặp nhỏ ở DTO không nhất thiết là xấu. Nếu hai mô hình có ngữ nghĩa và vòng đời khác nhau, tách chúng có thể giảm coupling hơn là ép dùng chung.

### 2.2. Thay đổi một phần gây ảnh hưởng toàn package

Package thường được build, version và phát hành như một đơn vị. Nếu một API thay đổi breaking, tất cả consumer của package có thể phải nâng version hoặc giữ lại bản cũ.

Ngay cả khi package manager hỗ trợ nhiều subpath, một package vẫn có thể có:

- Một chu kỳ release chung.
- Một chính sách tương thích chung.
- Một bộ dependency chung.
- Một owner hoặc pipeline phát hành chung.
- Một bề mặt bảo mật và license cần review chung.

Nếu các capability có nhịp thay đổi khác nhau, một release chung làm tăng coordination cost.

### 2.3. Dependency bắc cầu lan đến consumer không cần chúng

Ví dụ, consumer chỉ cần kiểu Money nhưng package Common cũng phụ thuộc vào ORM, HTTP client và SDK của cloud provider. Tùy cách đóng gói và hệ sinh thái, những dependency này có thể đi vào graph của consumer hoặc làm phức tạp quá trình cài đặt, audit và build.

~~~text
Checkout
  -> common
      -> money-types
      -> orm-toolkit
      -> http-client
      -> cloud-sdk
~~~

Checkout không dùng ORM hoặc cloud SDK nhưng vẫn phải xử lý dependency graph lớn hơn mức cần thiết. Điều này làm tăng rủi ro xung đột version, CVE, license và startup/runtime footprint.

### 2.4. Ownership trở nên mơ hồ

Khi nhiều team cùng thêm code vào một package Common, câu hỏi ai quyết định API, version và deprecation thường không rõ.

Một team có thể cần đổi enum để đáp ứng use case của mình, trong khi team khác cần giữ nguyên để tránh breaking change. Package trở thành nơi thương lượng liên tục giữa những consumer không cùng mục tiêu.

Một package có owner rõ và consumer rõ thường dễ quản lý hơn một package “của tất cả mọi người”.

### 2.5. Shared library có thể tạo dependency cycle

Nếu Common ban đầu chỉ chứa primitive, sau đó bắt đầu import domain type của Checkout hoặc Reporting, hướng phụ thuộc có thể trở nên vòng:

~~~mermaid
flowchart LR
    CHECKOUT[Checkout] --> COMMON[Common]
    COMMON --> REPORTING[Reporting]
    REPORTING --> CHECKOUT
~~~

Một thư viện nền tảng không nên cần biết chi tiết của consumer. Khi package dùng chung phụ thuộc ngược vào module ứng dụng, ranh giới và hướng phụ thuộc đã bị đảo lộn.

## 3. Chọn đơn vị chia sẻ theo cohesion và ownership

### 3.1. Cohesion quan trọng hơn số lượng consumer

Cohesion mô tả mức độ các thành phần trong một module cùng phục vụ một mục đích. Một thư viện tốt không cần chỉ có một class, nhưng các class trong đó nên cùng thay đổi vì một capability hoặc một hợp đồng.

Ví dụ, package Money có thể gồm:

~~~text
money/
  Money
  Currency
  MoneyParser
  RoundingMode
  MoneyFormatter
~~~

Nếu tất cả thành phần cùng bảo vệ biểu diễn số tiền và quy tắc tiền tệ, package có cohesion tương đối rõ.

Ngược lại, package SharedUtils có thể gồm:

~~~text
shared-utils/
  Money
  HttpRetry
  CsvExport
  PasswordPolicy
  DatabasePagination
  ImageResize
~~~

Các thành phần chỉ tình cờ được dùng nhiều nơi. Chúng không có cùng lý do thay đổi hoặc cùng ownership.

### 3.2. Nhóm theo capability, không chỉ theo kỹ thuật

Một cách phân nhóm có thể là:

~~~text
platform-contracts/
  money/
  identity/
  time/

order-contracts/
  OrderSummary
  OrderConfirmed

notification-contracts/
  NotificationRequest
  DeliveryStatus

reporting/
  ReportDateRange
  ReportRow
~~~

Không nhất thiết mỗi folder phải thành một package độc lập. Có thể giữ nhiều capability trong một repository nhưng có public API, build boundary và dependency rule rõ ràng.

Hãy chọn ranh giới dựa trên khả năng thay đổi và phát hành độc lập. Chỉ tách package khi nó giúp giảm coupling, ownership conflict hoặc release coupling đủ đáng kể.

### 3.3. Chia sẻ abstraction khi consumer thực sự có cùng nhu cầu

Một abstraction dùng chung hữu ích khi:

- Nhiều consumer cần cùng một khái niệm hoặc capability.
- Hợp đồng có ngữ nghĩa ổn định.
- Có thể mô tả rõ ai sở hữu và thay đổi nó.
- Consumer không phải kéo theo implementation không liên quan.
- Thay đổi có thể được quản lý tương thích.
- Có test xác nhận semantics của hợp đồng.

Không tạo package dùng chung chỉ vì hai đoạn code hiện tại giống nhau. Hai implementation có thể đang giải quyết hai chính sách khác nhau.

### 3.4. Tránh abstraction quá sớm

Khi hai module có code tương tự, trước tiên hãy hiểu vì sao chúng giống nhau và ai sở hữu quy tắc. Nếu chưa có bằng chứng chúng cần cùng một semantics, có thể giữ hai implementation nhỏ cho đến khi có nhu cầu chia sẻ rõ.

Việc tạo abstraction dùng chung quá sớm thường dẫn đến API tổng quát với nhiều option, flag và nhánh đặc biệt để phục vụ từng consumer.

## 4. Phân biệt các loại thành phần dùng chung

### 4.1. Primitive hoặc utility thuần

Một số thành phần nhỏ, không mang policy riêng của consumer, có thể dùng chung:

- Hàm xử lý ngày giờ có semantics rõ.
- Money và Currency value object.
- Parser cho một chuẩn dữ liệu.
- Result type hoặc error representation được chuẩn hóa.
- Hàm mã hóa/giải mã thuần có hợp đồng ổn định.

Utility nên độc lập với framework và side effect nếu mục tiêu là tái sử dụng rộng. Không dùng package tiện ích để đưa dependency vào mọi module.

### 4.2. Domain contract

Domain contract mô tả khái niệm hoặc thông điệp có ý nghĩa trong một bounded context. Ví dụ, OrderConfirmed là event contract cho các consumer cần biết đơn đã được xác nhận.

Contract cần xác định:

- Ý nghĩa field.
- Quy tắc tương thích.
- Versioning.
- Producer và consumer.
- Quy tắc thêm/bỏ field.
- Cách xử lý field không biết.
- Chính sách dữ liệu nhạy cảm.

Không đưa database entity hoặc object runtime của ORM vào package contract chỉ vì producer và consumer cùng dùng dữ liệu đó.

### 4.3. API client và adapter

HTTP client, SDK, database driver và message broker adapter thường thuộc hạ tầng. Không nên đặt chúng trong một package dùng chung mà domain module phải phụ thuộc chỉ để lấy một kiểu DTO.

Nếu nhiều module cần cùng một adapter, có thể chia sẻ implementation khi chúng thật sự dùng cùng protocol và lifecycle. Nếu nhu cầu khác nhau, hãy tạo adapter theo capability hoặc để module sở hữu adapter riêng.

### 4.4. DTO và view model

DTO phục vụ một boundary hoặc use case. Một OrderSummary cho màn hình checkout không nhất thiết là model phù hợp cho báo cáo tài chính.

Có thể tạo DTO riêng nếu:

- Field và semantics khác nhau.
- Consumer có lifecycle khác.
- Quyền truy cập khác nhau.
- Một nơi cần snapshot tại thời điểm, nơi khác cần dữ liệu hiện tại.
- Việc thay đổi schema nên được điều phối riêng.

Tránh dùng một DTO khổng lồ có hàng chục field optional cho mọi consumer. Điều đó tạo coupling vào một schema chung và làm rõ nghĩa dữ liệu khó hơn.

### 4.5. Configuration và constants

Không phải mọi enum hay constant đều thuộc thư viện toàn cục. Một status nội bộ của Checkout nên thuộc Checkout. Một mã event được trao đổi giữa nhiều service có thể thuộc event contract.

Chia sẻ constant chỉ khi giá trị và ý nghĩa được nhiều consumer cùng cam kết. Tránh package GlobalConstants chứa mọi mã, tên và flag của toàn hệ thống.

## 5. Thiết kế package theo interface nhỏ

### 5.1. Consumer chỉ phụ thuộc vào API nó cần

Một package lớn có thể cung cấp một interface rộng:

~~~ts
interface SharedPlatform {
  findCustomer(id: string): Promise<Customer>;
  saveOrder(order: Order): Promise<void>;
  sendEmail(message: EmailMessage): Promise<void>;
  exportCsv(report: Report): Promise<Uint8Array>;
  authorizePayment(input: PaymentInput): Promise<PaymentResult>;
}
~~~

Một module chỉ cần gửi email nhưng vẫn phụ thuộc vào một API bao gồm customer, order, report và payment. Điều này làm consumer biết đến capability không liên quan.

Có thể tách thành các hợp đồng nhỏ:

~~~ts
interface NotificationSender {
  send(message: NotificationMessage): Promise<DeliveryReceipt>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface PaymentAuthorizer {
  authorize(input: PaymentInput): Promise<PaymentResult>;
}
~~~

Các interface nhỏ nên được đặt ở nơi phù hợp với consumer và ownership của hợp đồng. Không nhất thiết phải gom chúng vào một package Common duy nhất.

### 5.2. Dependency Inversion giữ implementation ở phía ngoài

Application module nên phụ thuộc vào port có ý nghĩa với use case. Adapter triển khai port và phụ thuộc vào SDK hoặc framework cụ thể.

~~~mermaid
flowchart TD
    APP[Checkout Application] --> PORT[Payment Authorizer Port]
    ADAPTER[Payment Provider Adapter] --> PORT
    ADAPTER --> SDK[Vendor SDK]
~~~

Nếu Checkout import trực tiếp Vendor SDK, package ứng dụng bị coupling vào implementation. Nếu adapter nằm trong module hạ tầng riêng, thay SDK có thể tập trung ở adapter.

### 5.3. Một facade không nên che giấu một package khổng lồ

Facade có thể đơn giản hóa API, nhưng nếu facade chỉ chuyển tiếp đến hàng chục capability không liên quan, nó không giảm coupling. Nó chỉ che số lượng dependency phía sau.

Một facade tốt cung cấp một workflow hoặc capability gắn kết. Nếu consumer chỉ cần một phần nhỏ, cân nhắc port nhỏ hoặc submodule rõ ràng.

## 6. Ví dụ: tách một Common package thành các capability

### 6.1. Trước refactor

Giả sử monorepo có:

~~~text
packages/
  common/
    src/
      money/
      order/
      customer/
      payment/
      reporting/
      http/
      database/
      logging/
      index.ts
  checkout/
  reporting-app/
  support-app/
~~~

Package common export mọi thứ từ một barrel file:

~~~ts
export * from "./money/Money";
export * from "./order/Order";
export * from "./customer/Customer";
export * from "./payment/PaymentClient";
export * from "./reporting/ReportBuilder";
export * from "./http/HttpClient";
export * from "./database/Repository";
export * from "./logging/Logger";
~~~

Consumer import từ một namespace chung:

~~~ts
import {
  Money,
  Order,
  PaymentClient,
  HttpClient,
} from "@company/common";
~~~

Một module có thể import nhiều capability không liên quan. Barrel export làm API tiện dùng nhưng không chứng minh mọi phần nên thuộc cùng một package.

### 6.2. Xác định consumer và ownership

Trước khi tách, lập bảng:

| Thành phần | Consumer thực tế | Owner/nguồn thay đổi |
|---|---|---|
| Money | Checkout, Billing, Reporting | Domain/platform owner |
| Order domain model | Checkout, Order processing | Orders domain |
| Payment provider client | Checkout | Payments integration owner |
| ReportBuilder | Reporting app | Reporting team |
| HttpClient | Nhiều adapter | Platform integration owner |
| Database repository base | Một số adapter | Persistence/platform owner |
| Logger | Nhiều runtime component | Observability/platform owner |

Bảng này là đầu vào để xác định package. Nếu hai module chỉ chia sẻ cùng một kiểu primitive nhưng semantics khác nhau, không ép chúng dùng chung domain model.

### 6.3. Sau refactor

Một cách tổ chức có thể là:

~~~text
packages/
  money/
    src/
      Money.ts
      Currency.ts
  order-contracts/
    src/
      OrderSummary.ts
      OrderConfirmed.ts
  payment-port/
    src/
      PaymentAuthorizer.ts
  payment-adapter/
    src/
      VendorPaymentAdapter.ts
  reporting/
    src/
      ReportBuilder.ts
  http-platform/
    src/
      HttpTransport.ts
  observability/
    src/
      Logger.ts
  checkout/
  reporting-app/
  support-app/
~~~

Checkout chỉ phụ thuộc vào package cần thiết:

~~~ts
import { Money } from "@company/money";
import { OrderConfirmed } from "@company/order-contracts";
import { PaymentAuthorizer } from "@company/payment-port";
~~~

Reporting có thể phụ thuộc vào Money và các contract cần thiết, nhưng không cần kéo Payment SDK hoặc database adapter của Checkout vào.

Đây là một phương án minh họa. Tên package và mức chia nhỏ phải phù hợp với cấu trúc tổ chức, quy trình build và ranh giới deploy thực tế.

## 7. Quản lý version và tương thích giữa các thư viện nhỏ

### 7.1. Tách package không đồng nghĩa phải release tất cả độc lập

Một monorepo có thể có nhiều package nhưng vẫn dùng chung version hoặc release train. Điều đó có thể phù hợp nếu các package được phát hành và triển khai cùng nhau.

Lợi ích của ranh giới nhỏ là ownership, dependency và public API rõ hơn. Việc version độc lập chỉ cần khi consumer hoặc lifecycle thực sự cần phát hành riêng.

### 7.2. Đặt compatibility policy theo hợp đồng

Một package contract được nhiều consumer dùng cần quy tắc:

- Thêm field optional có tương thích với consumer cũ không?
- Consumer có bỏ qua field không nhận diện không?
- Có được đổi ý nghĩa field mà giữ tên không?
- Khi xóa field, cần thời gian deprecation bao lâu?
- Có version schema hoặc API không?
- Producer và consumer nâng cấp theo thứ tự nào?

Không nên thay đổi schema chung mà không kiểm tra consumer.

### 7.3. Tránh version coupling không cần thiết

Nếu tất cả package dùng chung một version dù không liên quan, một bản patch của Money có thể buộc Reporting nâng version package Notification dù nó không dùng. Có thể dùng independent package version, workspace protocol hoặc release tooling phù hợp.

Tuy nhiên, version độc lập cũng tăng quản trị. Chọn mô hình theo số lượng consumer, tần suất thay đổi và khả năng tự động hóa.

### 7.4. Lockfile vẫn cần được kiểm soát

Khi tách package, dependency graph có thể thay đổi. Cần review lockfile để phát hiện:

- Dependency bắc cầu được thêm hoặc bỏ.
- Version conflict mới.
- Package không còn được dùng.
- Native dependency hoặc install script mới.
- Thay đổi security advisory hoặc license.

Tách package không tự làm graph nhỏ hơn nếu mỗi package mới lại kéo toàn bộ Common vào như dependency.

## 8. Cách tránh duplication mà không tạo thư viện tổng hợp

### 8.1. Chia sẻ logic có cùng semantics

Nếu hai module thật sự dùng cùng một quy tắc và cần giữ cùng hành vi, có thể đặt quy tắc trong package/domain capability dùng chung.

Ví dụ, quy tắc chuyển đổi currency hoặc tính toán Money có thể được chia sẻ nếu cùng chính sách rounding và currency precision.

Nếu hai module có cùng đoạn code nhưng khác policy, hãy tách implementation. Code giống nhau không chứng minh semantics giống nhau.

### 8.2. Dùng adapter khi dữ liệu giống nhưng nguồn và hợp đồng khác

Một module có thể chuyển dữ liệu nội bộ sang DTO mà consumer khác cần. Thay vì chia sẻ entity chung, mỗi boundary có mapper phù hợp:

~~~ts
type CheckoutOrderView = {
  orderId: string;
  payableMinorUnits: number;
};

type ReportOrderRow = {
  reference: string;
  grossMinorUnits: number;
  confirmedOn: string;
};

function toCheckoutView(order: Order): CheckoutOrderView {
  return {
    orderId: order.id,
    payableMinorUnits: order.totalMinorUnits(),
  };
}

function toReportRow(order: Order): ReportOrderRow {
  return {
    reference: order.id,
    grossMinorUnits: order.totalMinorUnits(),
    confirmedOn: order.confirmedAt.toISOString(),
  };
}
~~~

Hai DTO có thể chứa dữ liệu liên quan nhưng phục vụ consumer và lifecycle khác nhau. Mapper tại boundary giữ domain representation bên trong owner.

### 8.3. Không tạo abstraction cho một dòng code chỉ vì nó lặp hai lần

Một đoạn mapping ngắn có thể để ở hai nơi nếu nó không mang policy chung và việc chia sẻ sẽ tạo dependency không cần thiết. Chi phí coupling của package mới có thể lớn hơn chi phí duplication nhỏ.

Ngược lại, một quy tắc nghiệp vụ phức tạp bị sao chép nhiều nơi có thể cần một owner chung hoặc contract test để tránh drift.

Hãy cân nhắc:

- Độ phức tạp và khả năng thay đổi của logic.
- Sự giống nhau về semantics.
- Tần suất thay đổi đồng thời.
- Chi phí phối hợp consumer.
- Khả năng kiểm thử độc lập.

### 8.4. Shared kernel chỉ dùng khi có ownership rõ

Trong một số hệ thống, nhiều bounded context có thể chia sẻ một tập nhỏ domain concept được thống nhất và quản trị như shared kernel.

Shared kernel cần:

- Phạm vi nhỏ và được ghi nhận.
- Owner hoặc cơ chế quyết định thay đổi rõ.
- Quy tắc tương thích.
- Consumer được thông báo và kiểm thử.
- Không biến thành nơi gom mọi model.

Nếu không có sự thống nhất về semantics, tách model theo bounded context thường an toàn hơn.

## 9. Quy trình tách thư viện dùng chung quá lớn

Khi package Common đã có nhiều consumer, không nên xóa hoặc di chuyển toàn bộ trong một bước. Có thể thực hiện theo trình tự:

1. **Đóng băng phạm vi:** xác định package, version và các consumer hiện tại.
2. **Lập dependency graph:** tìm import, package dependency, runtime usage và public export.
3. **Gán owner:** xác định team hoặc module chịu trách nhiệm cho từng capability.
4. **Phân loại thành phần:** domain contract, utility, DTO, adapter, framework integration hoặc test helper.
5. **Nhóm theo cohesion:** xác định thành phần có cùng semantics và lý do thay đổi.
6. **Thiết kế package đích:** chọn tên, public API, dependency direction và version policy.
7. **Tách một capability nhỏ:** bắt đầu với phần có consumer và boundary rõ.
8. **Chuyển implementation:** di chuyển code, thêm adapter hoặc compatibility export khi cần.
9. **Migrate consumer:** cập nhật import và manifest theo từng nhóm.
10. **Kiểm thử:** build, unit, contract, integration và architecture tests.
11. **Quan sát dependency graph:** xác nhận consumer không kéo dependency không cần thiết.
12. **Deprecate API cũ:** thông báo, đặt thời hạn và theo dõi usage.
13. **Loại bỏ phần cũ:** chỉ xóa khi không còn consumer hoặc đã xử lý tương thích.
14. **Đo lại:** so sánh build graph, release coordination và phạm vi thay đổi trước/sau.

Ưu tiên tách theo capability có ranh giới rõ và ít consumer trước. Không cần tạo nhiều package mới cùng lúc nếu quy trình build, ownership và versioning chưa sẵn sàng.

## 10. Kiểm thử và bảo vệ ranh giới package

### 10.1. Kiểm tra dependency direction

Có thể đặt architecture rule để domain package không phụ thuộc vào adapter hoặc framework:

~~~text
Rule:
  domain-contracts
  MUST NOT depend on:
    payment-adapter
    database-adapter
    web-framework
    reporting-app
~~~

Các adapter có thể phụ thuộc vào contract; chiều ngược lại cần được xem xét. Quy tắc cụ thể tùy kiến trúc, nhưng nên được kiểm tra tự động trong CI.

### 10.2. Contract test cho package dùng chung

Nếu nhiều consumer dựa vào một contract, test cần xác nhận semantics:

- Field bắt buộc và optional.
- Quy tắc version/schema.
- Mapping và serialization.
- Hành vi khi field mới xuất hiện.
- Giá trị biên và enum không nhận diện.
- Error representation.

Contract test giúp thay đổi package mà không phải phụ thuộc vào mọi implementation consumer trong một unit test.

### 10.3. Integration test cho adapter

Package chứa HTTP, database hoặc broker adapter cần test với hệ thống hoặc test container phù hợp. Unit test của contract không chứng minh adapter thực hiện đúng protocol.

Tách contract và adapter giúp test mỗi phần theo đúng trách nhiệm.

### 10.4. Kiểm tra consumer thực tế

Sau khi tách, build tất cả consumer được hỗ trợ và kiểm tra:

- Không còn import path cũ ngoài compatibility window.
- Không có dependency cycle mới.
- Package nhỏ không kéo dependency không cần thiết.
- Runtime artifact chứa đúng thư viện.
- Consumer có thể nâng version theo chính sách đã công bố.

## 11. Khi nào nên giữ một thư viện dùng chung?

Không phải mọi thư viện dùng chung đều cần tách. Có thể giữ nguyên nếu:

- Các thành phần cùng phục vụ một capability.
- Chúng có cùng owner và lifecycle.
- Consumer thường cần chúng cùng nhau.
- Chúng có cùng chính sách tương thích.
- Package có dependency graph nhỏ và rõ.
- Việc tách sẽ tạo coordination overhead lớn hơn lợi ích.

Ví dụ, một package Money chứa Money, Currency và rounding policy có thể là một ranh giới tốt. Một package Payment Contracts chứa các type và event schema của cùng capability thanh toán cũng có thể hợp lý.

Một package không cần nhỏ nhất có thể. Nó cần đủ gắn kết để consumer hiểu điều mình đang phụ thuộc và owner có thể quản lý thay đổi.

## 12. Những sai lầm thường gặp khi tách shared library

### 12.1. Chia package theo từng class

Mỗi class thành một package có thể tạo quá nhiều manifest, version và dependency edge. Hãy nhóm theo capability và ownership.

### 12.2. Tách folder nhưng vẫn giữ một package phát hành chung

Tổ chức thư mục rõ hơn có ích, nhưng không giảm release coupling nếu tất cả vẫn build, version và publish như một package duy nhất. Xác định mục tiêu thực tế của việc tách.

### 12.3. Tạo package mới nhưng vẫn phụ thuộc vào Common cũ

Nếu package mới import lại Common để lấy một type, consumer có thể vẫn kéo toàn bộ dependency graph cũ. Chuyển type cần thiết vào contract nhỏ phù hợp hoặc thiết kế mapping tại boundary.

### 12.4. Dùng một DTO cho mọi bounded context

Các consumer có thể có ngữ nghĩa và quyền truy cập khác nhau. Một DTO tổng quát với nhiều field optional làm hợp đồng khó hiểu và khiến thay đổi ở một context ảnh hưởng context khác.

### 12.5. Để package contract chứa implementation

Contract nên mô tả dữ liệu và capability. Không nhúng database client, HTTP transport hoặc vendor SDK vào package chỉ để consumer dùng chung một type.

### 12.6. Không xác định owner sau khi tách

Nhiều package nhỏ nhưng không ai chịu trách nhiệm vẫn tạo ra vấn đề phối hợp. Mỗi capability cần owner và quy trình review rõ.

### 12.7. Xóa API cũ quá sớm

Consumer có thể vẫn đang dùng package Common. Dùng compatibility export hoặc deprecation window khi cần, theo dõi usage và chỉ xóa khi migration hoàn tất.

### 12.8. Tối ưu số package thay vì tác động thay đổi

Nhiều package không tự động có coupling thấp. Đánh giá xem consumer có ít phụ thuộc không liên quan hơn, thay đổi có ít lan rộng hơn và release có độc lập hơn không.

## 13. Checklist đánh giá thư viện dùng chung

- [ ] Package có một capability và mục đích gắn kết rõ không?
- [ ] Các thành phần có cùng owner và lý do thay đổi không?
- [ ] Consumer có thực sự cần cùng một semantics hay chỉ dùng code giống nhau?
- [ ] Có DTO, entity hoặc enum thuộc bounded context khác nhau bị gom chung không?
- [ ] Package có kéo theo framework, database hoặc vendor SDK không cần thiết không?
- [ ] Consumer chỉ cần một phần nhỏ có thể phụ thuộc riêng vào API đó không?
- [ ] Public API có làm lộ implementation hoặc representation nội bộ không?
- [ ] Dependency direction có đi theo abstraction và ownership phù hợp không?
- [ ] Có dependency cycle hoặc import ngược từ shared vào consumer không?
- [ ] Version và compatibility policy có được công bố rõ không?
- [ ] Có contract test và architecture test bảo vệ boundary không?
- [ ] Việc tách có làm giảm release coordination và tác động dây chuyền thực tế không?
- [ ] Có owner, migration plan và deprecation window cho API cũ không?
- [ ] Có đo lại dependency graph và build artifact sau refactor không?

**Kết luận:** Một thư viện dùng chung quá lớn biến những capability có lý do thay đổi khác nhau thành một đơn vị phụ thuộc và phát hành chung. Hãy chia sẻ theo semantics, cohesion và ownership; giữ contract nhỏ; đặt adapter và implementation ở phía ngoài; đồng thời chỉ tách package khi nó làm rõ ranh giới hoặc giảm tác động thay đổi thực tế. Tái sử dụng tốt không phải là gom mọi code giống nhau vào một nơi, mà là để các consumer cùng dựa vào một hợp đồng đúng nghĩa và chỉ phụ thuộc vào capability họ thật sự cần.

