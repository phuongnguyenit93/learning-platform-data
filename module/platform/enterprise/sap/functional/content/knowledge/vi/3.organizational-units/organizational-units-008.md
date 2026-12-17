# Kiểm chứng assignment giữa các đơn vị bằng kịch bản giao dịch thực tế

Một quan hệ tổ chức đã lưu trong cấu hình chưa chứng minh quy trình sẽ sử dụng đúng quan hệ đó. Đơn mua có thể mặc định plant khác, đơn bán có thể dùng kênh phân phối khác hoặc người kiểm thử có thể tạo chứng từ trong một client chưa nhận đủ thay đổi. Khi đó, ảnh cấu hình đúng vẫn chưa giải thích được kết quả giao dịch.

Trong vai trò SAP functional, bạn cần chứng minh một chuỗi có thể kiểm tra lại: **assignment đã được thiết lập trong đúng môi trường → dữ liệu và chứng từ sử dụng đúng tổ hợp → giao dịch tạo đúng lượng, trạng thái và bút toán**. Bài học tổ chức một kịch bản mua rồi bán cùng vật tư để kiểm tra các điểm nối giữa mua hàng, logistics, tài chính và hoạt động bán hàng.

Bối cảnh chính là SAP S/4HANA với quy trình mua nhập kho và bán từ kho giản lược. Các mã và số liệu là giả định học tập. Chỉ thực hiện các bước trên môi trường và dữ liệu được giao; loại công cụ cấu hình, tên ứng dụng cùng hành vi kiểm tra cụ thể phải được xác nhận theo phiên bản.

## 1. Assignment là đối tượng cần kiểm chứng, không phải tên một ca kiểm thử

Assignment là quan hệ giữa các đơn vị hoặc phạm vi tổ chức. Cần ghi đầy đủ hai phía và những thành phần làm nên khóa quan hệ.

Ví dụ:

| Quan hệ | Cách ghi đủ để kiểm tra | Cách ghi dễ gây nhầm |
|---|---|---|
| Plant–company code | P100 thuộc C100 | “Plant đã gán công ty” |
| Purchasing organization–plant | O100 được mua cho P100 | “O100 đã gán C100 nên mua mọi plant C100 được” |
| Storage location trong plant | P100/S001 | Chỉ ghi S001 |
| Sales organization–company code | S100 thuộc C100 | “Bán hàng dùng C100” |
| Distribution chain–plant | S100/10 được dùng P100 theo quan hệ đang xét | Chỉ ghi S100–P100 rồi bỏ kênh |
| Shipping point–plant | SP01 phục vụ P100 | “SP01 tồn tại” |

Đối với mua hàng, SAP nêu rõ gán purchasing organization với company code không thay thế quan hệ purchasing organization với các plant được phục vụ. Mô hình mua xuyên company code cũng có cách tổ chức khác với mô hình mua trong một company code. [Nguồn: SAP Learning — các đơn vị tổ chức mua hàng](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/identifying-organizational-elements-in-purchasing_d9e3283b-401a-4660-9b40-d27133d15b89).

Đối với bán hàng, plant được liên kết với tổ hợp sales organization và distribution channel. Khi kiểm thử, phải giữ đúng cả hai thành phần của distribution chain. [Nguồn: SAP Help — Assign Sales Organization–Distribution Channel to Plant](https://help.sap.com/docs/s4hana-best-practices/setting-up-customer-returns-bkp/assign-sales-organization-distribution-channel-distribution-chain-to-plant).

Một ca kiểm thử có thể đi qua nhiều assignment, nhưng phải nêu được đang chứng minh điều gì ở từng điểm. Tên ca “kiểm tra tổ chức” không đủ để giao thực hiện hoặc kết luận.

## 2. Tách ba lớp bằng chứng

| Lớp | Điều cần chứng minh | Ví dụ |
|---|---|---|
| Cấu trúc | Quan hệ đúng tồn tại và có hiệu lực ở môi trường đích | P100 → C100; O100 → P100 |
| Sử dụng | Chứng từ thực tế mang đúng tổ hợp của ca | PO01 dùng O100/P100/C100, không bị mặc định sang plant khác |
| Kết quả | Sự kiện ghi nhận đúng lượng, giá trị và phạm vi kế toán | Nhập kho vào P100/S001, bút toán thuộc C100 |

Các lớp bổ sung cho nhau:

- Cấu hình có nhưng chứng từ dùng tổ hợp khác: chưa kiểm được assignment mục tiêu.
- Chứng từ lưu được nhưng chưa thực hiện sự kiện có giá trị: chưa kiểm được kết quả kế toán.
- Bút toán có số tiền đúng nhưng thuộc sai company code: chưa đạt yêu cầu.
- Hệ thống báo lỗi nhưng lỗi do thiếu dữ liệu chủ: chưa chứng minh được kiểm soát assignment.

Một ca có thể thành công về một phần và chưa đủ bằng chứng ở phần khác. Ghi rõ giới hạn, không lấy một bước chạy được để đánh dấu toàn bộ chuỗi đạt.

## 3. Xác định phạm vi và môi trường kiểm thử

Trước khi tạo chứng từ:

1. Xác nhận sản phẩm, phiên bản, hệ thống và client/tenant hoặc ngữ cảnh dữ liệu áp dụng.
2. Xác nhận assignment đã được triển khai vào chính nơi sẽ chạy giao dịch.
3. Ghi phạm vi tổ chức, loại quy trình và các ngoại lệ nằm trong ca.
4. Kiểm tra tài khoản có tác vụ và phạm vi xem kết quả cần thiết.
5. Chuẩn bị dữ liệu chủ, tồn đầu, ngày/kỳ cùng quy tắc phân chia theo học viên.
6. Chốt kỳ vọng và bằng chứng trước khi thực hiện.

Không so cấu hình development với giao dịch ở test rồi bỏ qua trạng thái triển khai. Không dùng giao dịch production làm dữ liệu thử khi bài được giao trên đào tạo.

Nếu quyền xem kế toán bị giới hạn, sắp xếp bằng chứng từ người có quyền trong phạm vi được phép. Không ghi “đã xác nhận bút toán” chỉ vì người học nhìn thấy số chứng từ logistics.

## 4. Thiết kế ma trận truy vết từ assignment đến giao dịch

Ví dụ ma trận cho bài:

| Mã kiểm chứng | Assignment mục tiêu | Giao dịch bộc lộ quan hệ | Bằng chứng chính |
|---|---|---|---|
| A01 | P100 → C100 | Nhận hàng có định giá | Plant trên dòng vật tư, company code trên bút toán |
| A02 | O100 → P100, O100 → C100 trong mô hình đã chọn | Tạo đơn mua | Tổ chức mua, plant, company code và kết quả kiểm tra |
| A03 | S001 thuộc P100 | Nhận hàng | Tổ hợp nguồn/đích trên chứng từ và tồn |
| A04 | S100 → C100 | Ghi sổ hóa đơn bán | Sales organization nguồn và company code kế toán |
| A05 | S100/10 → P100 | Đơn bán và giao hàng | Distribution chain, plant giao và dòng tham chiếu |
| A06 | SP01 ↔ P100 cùng quy tắc xác định | Delivery | Shipping point thực tế và plant của dòng |

Mối liên kết giữa plant và company code giúp nối logistics với phạm vi kế toán; shipping point hỗ trợ xử lý giao hàng theo quan hệ tổ chức. SAP mô tả các quan hệ này trong hướng dẫn cấu trúc cho delivery processing. [Nguồn: SAP Learning — organizational units for delivery processing](https://learning.sap.com/courses/configuring-delivery-processing-in-sap-s-4hana-sales/maintaining-the-organizational-units-for-delivery-processing_d4f1e693-5e4f-4dce-9f22-ba50d7d12ca6).

Ma trận là phạm vi của ca, không phải mô tả toàn bộ cấu trúc SAP. Nếu dự án dùng cross-company purchasing, intercompany sales hoặc thiết kế khác, thay ma trận và kỳ vọng theo đúng mô hình đó.

## 5. Bộ dữ liệu xuyên suốt

### 5.1. Cấu trúc và dữ liệu chủ

| Đối tượng | Dữ liệu giả định |
|---|---|
| Mã công ty | C100 |
| Plant / storage location | P100 / S001 |
| Purchasing organization | O100, gán C100 và được mua cho P100 |
| Sales organization | S100, gán C100 |
| Distribution channel / division | 10 / 00; sales area S100/10/00 được phép dùng |
| Distribution chain–plant | S100/10 được giao hàng từ P100 |
| Shipping point | SP01, được gán P100 và xác định đúng cho dữ liệu của ca |
| Nhà cung cấp / khách hàng | NCC01 / KH01, đủ dữ liệu trong các phạm vi cần dùng |
| Vật tư | VT01, đủ dữ liệu mua, bán, tồn và định giá tại P100 |
| Đơn vị / tiền tệ | Chiếc / VND |

Tất cả quan hệ trên cần được xem lại trong môi trường đích. Mã tồn tại riêng lẻ không thay thế việc có quan hệ hợp lệ.

### 5.2. Dữ liệu giao dịch

| Dữ kiện | Giá trị |
|---|---:|
| Tồn đầu của VT01 trong bộ dữ liệu | 0 chiếc |
| Lượng mua | 100 chiếc |
| Giá mua/giá trị định giá giả định | 100.000 VND/chiếc |
| Lượng nhận và hóa đơn mua | 100 chiếc |
| Lượng bán/giao và hóa đơn bán | 30 chiếc |
| Giá bán | 150.000 VND/chiếc |

Giả định:

1. Quy trình mua nhập kho và bán từ tồn kho trong cùng C100; không có mua/bán liên công ty.
2. Tồn và giá trị không bị ảnh hưởng bởi giao dịch của người khác.
3. Giá trị nhận bằng lượng nhân giá mua, giá vốn khi xuất là 100.000 VND/chiếc và không đổi trong bài.
4. Không thuế, phí, chiết khấu, ngoại tệ, chênh lệch giá, trả hàng, hủy hoặc nghiệp vụ bổ sung.
5. Các điều kiện phê duyệt, ngày, kỳ, tồn khả dụng và giao hàng đều đã được đáp ứng.
6. Hóa đơn mua và bán cần được ghi sổ kế toán; chưa thanh toán hoặc thu tiền.
7. Tài khoản trong phần đối chiếu gọi theo chức năng. Số hiệu và các chiều chi tiết phải lấy theo thiết kế môi trường.

Đây là **một chuỗi liên tiếp**. Nhận 100 chiếc là nguồn để bán 30 chiếc; không tạo thêm tồn đầu cho nhánh bán nếu đang chạy cùng bộ dữ liệu.

## 6. Chuẩn bị điều kiện để kết quả không bị nhiễu

Một ca nhằm kiểm assignment nhưng dữ liệu khác chưa hợp lệ sẽ khó kết luận.

Trước chạy, kiểm tra:

- NCC01 có phần dữ liệu cần thiết cho O100/C100; KH01 có dữ liệu phù hợp C100 và sales area của ca.
- VT01 có đủ đơn vị, dữ liệu plant, mua/bán và định giá.
- Tài khoản cùng quy tắc xác định được chuẩn bị cho các sự kiện.
- Ngày nghiệp vụ và kỳ được phép.
- Điều kiện chọn dòng giao hàng, shipping conditions và loading group cho ra SP01.
- Có mã tham chiếu nhận diện ca và học viên.

Không nhất thiết phải tự cấu hình tất cả phần trên trong bài này. Có thể dùng dữ liệu đã được lớp học chuẩn bị, nhưng trạng thái của chúng phải được xác nhận.

Nếu đầu vào bị thiếu, ghi ca chưa sẵn sàng hoặc bị chặn bởi điều kiện đó. Không sửa nhiều cấu hình trong lúc chạy rồi đánh dấu ca ban đầu đã đạt mà không lưu lại thay đổi.

## 7. Thực hiện nhánh mua hàng

### 7.1. Tạo PO01

Tạo đơn mua theo tác vụ được cấp, dùng C100, O100, NCC01 và dòng VT01 tại P100/S001, lượng 100 chiếc, giá 100.000 VND/chiếc.

Kiểm tra giá trị sau mặc định và trước lưu. Nếu plant hoặc company code được thay tự động, đối chiếu lại với ca; một chứng từ lưu thành công dưới tổ hợp khác không chứng minh được tổ hợp mục tiêu.

Sau lưu và mở lại:

```text
Company code = C100.
Purchasing organization = O100.
Plant = P100; storage location theo phạm vi = S001.
Lượng = 100 chiếc.
Giá trị thuần giả định = 10.000.000 VND.
```

Giữ số đơn và dòng để lần theo nhận hàng cùng hóa đơn. Trong tình huống này tạo đơn chưa ghi nhận bút toán sổ cái thực tế.

### 7.2. Nhận 100 chiếc có tham chiếu PO01

Kiểm tra tham chiếu dòng, plant, storage location và đơn vị. Thực hiện nhận theo quy trình được giao.

Bằng chứng kỳ vọng:

| Đối tượng kiểm tra | Kết quả |
|---|---|
| Chứng từ vật tư | VT01, 100 chiếc, P100/S001, đúng tham chiếu PO01/dòng |
| Tồn | P100/S001 tăng 100 chiếc |
| Giá trị nhận | 10.000.000 VND |
| Kế toán | Thuộc C100 và liên kết được với sự kiện nhận |

Bút toán theo chức năng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Hàng tồn kho | 10.000.000 | — |
| GR/IR — trung gian nhận hàng/nhận hóa đơn | — | 10.000.000 |

Đây là điểm kiểm A01 và A03 rõ hơn việc chỉ lưu đơn: logistics đã tạo tác động trong phạm vi kế toán mong đợi và lượng nằm đúng nơi.

### 7.3. Ghi sổ hóa đơn mua

Tạo hóa đơn 100 chiếc, giá trị 10.000.000 VND, tham chiếu nguồn đúng theo quy trình. Kiểm tra NCC01, C100, tiền tệ và trạng thái đã ghi sổ.

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GR/IR | 10.000.000 | — |
| Phải trả NCC01 | — | 10.000.000 |

Sau bước này, tồn vẫn 100 chiếc trị giá 10.000.000 VND; GR/IR của chuỗi bằng không; phải trả NCC01 Có 10.000.000 VND và chưa thanh toán.

Không dùng số dư GR/IR toàn tài khoản để đối chiếu ca nếu tài khoản chứa nhiều giao dịch khác. Lọc theo phạm vi chứng từ và thời điểm nhất quán.

## 8. Thực hiện nhánh bán hàng

### 8.1. Tạo SO01 với sales area được giao

Dùng S100/10/00, KH01 và VT01, lượng 30 chiếc, giá bán 150.000 VND/chiếc. Kiểm tra plant giao P100 và shipping point SP01 thực tế.

Giá trị đơn là 4.500.000 VND. Mở lại sau lưu và giữ đầy đủ số đơn/dòng.

Đây là bằng chứng sử dụng A05/A06; chưa đủ để xác nhận hàng đã xuất hoặc doanh thu đã ghi nhận. Nếu ngày xác nhận hoặc shipping point khác kỳ vọng, kiểm tra dữ liệu đầu vào và quy tắc thay vì bỏ qua để làm tiếp.

### 8.2. Tạo delivery và ghi nhận xuất kho

Tạo delivery với tham chiếu SO01, đúng SP01 và lượng 30 chiếc. Hoàn tất các bước kho được giao, sau đó ghi nhận goods issue.

Phân biệt ba bằng chứng:

1. Delivery tồn tại và có SP01.
2. Dòng delivery dùng VT01/P100/S001 và đúng lượng.
3. Xuất kho đã được ghi nhận, có chứng từ cùng tác động lượng/giá trị.

Kết quả:

```text
Tồn sau xuất = 100 - 30 = 70 chiếc.
Giá vốn = 30 × 100.000 = 3.000.000 VND.
Giá trị tồn còn = 7.000.000 VND.
```

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Giá vốn hàng bán | 3.000.000 | — |
| Hàng tồn kho | — | 3.000.000 |

Kiểm tra bút toán và tham chiếu thuộc C100. Chọn đúng SP01 không tự chứng minh tài khoản giá vốn đúng; cần đối chiếu các yếu tố xác định tài khoản có liên quan.

### 8.3. Lập hóa đơn bán và kiểm tra kế toán

Lập hóa đơn đúng nguồn, lượng 30 chiếc, giá trị 4.500.000 VND. Xác nhận đã ghi nhận kế toán, không chỉ đã cấp số hóa đơn.

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải thu KH01 | 4.500.000 | — |
| Doanh thu | — | 4.500.000 |

Kiểm tra sales organization nguồn S100 và company code của chứng từ kế toán là C100. Vì bài giả định bán trong cùng company code, một tác động vào company code khác sẽ cần điều tra; không giải thích nó như intercompany sales khi quy trình đó không thuộc bộ giả định.

Chưa thu tiền nên phải thu còn mở. Chưa thanh toán nhà cung cấp nên phải trả vẫn còn mở. Hai khoản thuộc hai đối tượng và không được tự bù trừ khi đối chiếu.

## 9. Đối chiếu toàn chuỗi bằng lượng và giá trị

### 9.1. Bảng trạng thái tại các mốc

| Mốc | Tồn VT01 | Giá trị tồn | GR/IR của chuỗi | Phải trả | Phải thu |
|---|---:|---:|---:|---:|---:|
| Đầu | 0 | 0 | 0 | 0 | 0 |
| Nhận 100 | 100 | 10.000.000 | Có 10.000.000 | 0 | 0 |
| Hóa đơn mua | 100 | 10.000.000 | 0 | Có 10.000.000 | 0 |
| Xuất bán 30 | 70 | 7.000.000 | 0 | Có 10.000.000 | 0 |
| Hóa đơn bán | 70 | 7.000.000 | 0 | Có 10.000.000 | Nợ 4.500.000 |

Đơn vị tiền là VND; lượng tồn là chiếc. Các giá trị giới hạn trong bộ dữ liệu, không đại diện số dư toàn doanh nghiệp.

### 9.2. Các phương trình kiểm tra

```text
Lượng tồn cuối = lượng đầu + nhận - xuất
              = 0 + 100 - 30 = 70 chiếc.

Giá trị tồn cuối = 10.000.000 - 3.000.000 = 7.000.000 VND.

GR/IR = Có nhận 10.000.000 - Nợ hóa đơn mua 10.000.000 = 0.

Doanh thu = 30 × 150.000 = 4.500.000 VND.
Giá vốn = 30 × 100.000 = 3.000.000 VND.
```

Lượng và giá trị đúng mới là một phần. Phải kiểm tra chúng nằm ở đúng tổ chức, đối tác và chứng từ nguồn. Một khoản 10.000.000 VND vào sai nhà cung cấp không đạt chỉ vì tổng phải trả không đổi.

### 9.3. Truy vết hai nhánh

```mermaid
flowchart LR
    A[Assignment và dữ liệu chủ] --> P[PO01 - C100/O100/P100]
    P --> G[Nhận 100 - P100/S001]
    G --> GF[FI nhận - C100]
    P --> PI[Hóa đơn mua - NCC01]
    PI --> PF[FI phải trả - C100]
    G --> ST[Tồn làm nguồn bán]
    A --> S[SO01 - S100/10/00 - P100]
    ST --> D[Delivery - SP01]
    S --> D
    D --> GI[Xuất 30 và FI giá vốn]
    D --> SI[Hóa đơn bán và FI phải thu]
```

Mũi tên từ tồn sang delivery chỉ quan hệ dùng nguồn cung trong tình huống, không khẳng định hệ thống lưu một quan hệ một-một giữa lần nhận cụ thể và lần xuất nếu mô hình không theo dõi như vậy.

Giữ khóa nguồn để nối các chứng từ thực sự tham chiếu nhau. Không ghép hóa đơn mua và bán chỉ vì cùng vật tư hoặc cùng plant.

## 10. Ca âm: chứng minh điều gì xảy ra với tổ hợp không hợp lệ

Một đường đi đúng chưa kiểm tra được giới hạn assignment. Tuy nhiên, ca âm cần được chuẩn bị để lỗi do chính quan hệ đang xét.

### 10.1. Nguyên tắc thiết kế

- Chọn một quan hệ mục tiêu và chỉ thay một yếu tố quyết định khi có thể.
- Các dữ liệu khác, quyền và trạng thái phải đủ điều kiện để không che lỗi assignment.
- Dùng đối tượng thử được chuẩn bị riêng; không xóa assignment đang phục vụ người khác.
- Xác định điểm kiểm tra và hành vi kỳ vọng theo đúng loại chứng từ/phiên bản.
- Không hoàn tất ghi sổ một giao dịch sai chỉ để xem số liệu sẽ đi đâu.

“Chỉ thay một yếu tố” là nguyên tắc thiết kế dữ liệu. Nếu hệ thống tự mặc định các giá trị liên quan sau thay đổi, phải ghi lại toàn bộ tổ hợp cuối và đánh giá xem ca còn đúng mục tiêu không.

### 10.2. Ví dụ ca âm purchasing organization–plant

Giả sử lớp học đã chuẩn bị P300 thuộc C100, dữ liệu vật tư/nhà cung cấp cùng quyền phù hợp. P300 được phục vụ bởi O300, không có quan hệ O100–P300 theo thiết kế.

Ca kiểm tra dùng O100 với P300. Kỳ vọng là tổ hợp không được chấp nhận như một nghiệp vụ mua hợp lệ trong mô hình đã xác nhận; ghi chính xác hệ thống kiểm tra ở trường, khi kiểm tra chứng từ hay khi lưu.

Nếu hệ thống báo lỗi vì VT01 chưa có dữ liệu tại P300, ca **chưa chứng minh được assignment**. Cần hoàn thiện dữ liệu thử hoặc ghi ca bị chặn bởi điều kiện trước, rồi chạy lại ca mục tiêu.

Nếu hệ thống tự đổi O100 thành O300 và chứng từ lưu được, đó là một tổ hợp khác. Không đánh dấu ca O100/P300 đã được phép chỉ từ thông báo lưu thành công.

### 10.3. Ví dụ ca âm distribution chain–plant

Chuẩn bị một plant có dữ liệu hợp lệ nhưng không được gán cho S100/10 trong phạm vi thiết kế. Thử dùng plant đó trên dòng bán theo quy tắc môi trường; quan sát kiểm tra và thông báo.

Không tự coi một giao dịch khác company code là chắc chắn không hợp lệ cho mọi SAP. Một số thiết kế có quy trình liên công ty hợp lệ. Ca âm phải dựa trên assignment và phạm vi đã chốt, không dựa trên giả định “khác công ty luôn bị cấm”.

### 10.4. Ghi kết quả ca âm

```text
Assignment mục tiêu:
Tổ hợp hợp lệ đối chứng:
Tổ hợp thử không hợp lệ:
Các điều kiện khác đã xác nhận:
Điểm hệ thống kiểm tra:
Thông báo và tổ hợp thực tế sau mặc định:
Có chứng từ nháp/chứng từ đã lưu nào phát sinh không:
Kết luận về đúng quan hệ mục tiêu:
```

Một lỗi không đúng nguyên nhân là kết quả cần phân tích, không phải ca âm đã đạt. Một bản nháp có thể được phép lưu nhưng chưa được xử lý tiếp; phải đọc đúng hành vi được yêu cầu ở điểm kiểm soát.

## 11. Chẩn đoán sai lệch bằng loại bằng chứng

| Hiện tượng | Nhóm cần kiểm tra trước | Không nên kết luận ngay |
|---|---|---|
| Đơn mua không chấp nhận plant | Quan hệ O100–plant, company code và dữ liệu chủ | Mọi lỗi plant đều do assignment |
| Đơn bán không nhận vật tư | Dữ liệu sales area/distribution chain, loại dòng và plant | Chỉ cần gán thêm plant là đủ |
| Có đơn nhưng không có delivery | Ngày, lượng đủ điều kiện, chặn, shipping point và quyền | Assignment sales đã sai |
| Nhận vào đúng plant nhưng sai kho | Storage location trên dòng và quy tắc mặc định | Quan hệ plant–company code sai |
| Kế toán thuộc company code khác | Tổ chức thật trên nguồn, mô hình quy trình và liên kết chứng từ | Do số tài khoản tự thay company code |
| Cấu hình đúng ở development, test vẫn lỗi | Trạng thái triển khai và dữ liệu của test | Giao dịch test chứng minh cấu hình chưa từng đúng |
| Tổng tiền đúng nhưng báo cáo theo tổ chức sai | Khóa nhóm, chiều phân tích và nguồn dữ liệu | Kế toán đúng thì mọi assignment đều đúng |
| Ca âm lỗi do quyền | Phạm vi quyền và dữ liệu thử | Đã chứng minh tổ hợp bị chặn bởi assignment |

Đi từ chứng từ thực tế về cấu hình, thay vì sửa cấu hình dựa trên giá trị lẽ ra phải có. Một mặc định hoặc thao tác tay có thể đã đổi tổ hợp trước khi bước lỗi xuất hiện.

## 12. Mở rộng sang kiểm soát chi phí và sản xuất

Không cần chạy mọi phân hệ trong một ca để chứng minh cấu trúc. Khi phạm vi có liên quan, bổ sung nhánh riêng với dữ liệu rõ.

Ví dụ, sau chuỗi chính còn 70 chiếc. Nếu bài mở rộng cho phép xuất dùng 10 chiếc từ P100/S001 cho trung tâm chi phí CC01 hợp lệ thuộc phạm vi C100 và ngày có hiệu lực:

```text
Tồn sau xuất dùng = 70 - 10 = 60 chiếc.
Giá trị tồn = 6.000.000 VND.
Chi phí xuất dùng thêm = 1.000.000 VND.
```

Kiểm tra đối tượng chi phí có hiệu lực, company code liên quan, bút toán và báo cáo đối tượng theo thiết kế. Không chỉ nhìn tên CC01 vì một mã có thể cần ngữ cảnh kiểm soát hoặc thời gian hiệu lực để hiểu đúng.

Nhánh này làm tăng chi phí tiêu dùng, không thay doanh thu 4.500.000 VND hay công nợ đã ghi nhận trong chuỗi. Đừng cộng nhầm khoản xuất dùng vào giá vốn bán hàng nếu nó được ghi nhận theo chức năng khác.

Với lệnh sản xuất, thiết kế ca theo plant của lệnh, cấp phát vật tư, nhập thành phẩm và đối tượng tập hợp chi phí. Không thay lệnh bằng trung tâm chi phí chỉ để thử một bút toán; hai luồng có ý nghĩa khác nhau.

## 13. Hồ sơ kết quả và tiêu chí chấp nhận

Một báo cáo kiểm chứng nên có:

| Nội dung | Yêu cầu |
|---|---|
| Phạm vi | Danh sách assignment và loại quy trình thực sự được chạy |
| Môi trường | Định danh, phiên bản/ngữ cảnh và thời điểm |
| Điều kiện trước | Dữ liệu chủ, quyền, tồn đầu, kỳ và giả định |
| Chứng từ | Khóa nguồn/đích, dòng và liên kết |
| Kết quả | Giá trị mong đợi, thực tế, trạng thái và bằng chứng |
| Ca âm | Đúng tổ hợp, nguyên nhân từ chối và giới hạn kết luận |
| Sai lệch | Mô tả, nhóm nguyên nhân, người xử lý và ca cần chạy lại |
| Kết luận | Đạt, không đạt hoặc chưa đủ bằng chứng theo từng mục |

Không dùng “đạt toàn bộ tổ chức” khi chỉ chạy O100/P100 và S100/10/P100. Những plant, kênh hoặc loại quy trình khác chưa có bằng chứng phải nằm ngoài kết luận.

Sau sửa một assignment, kiểm lại ca bị ảnh hưởng và các nhánh liên quan có lý do rõ ràng. Ví dụ đổi plant giao có thể ảnh hưởng shipping point, tồn và kế toán; không chỉ kiểm rằng trường plant nhập được.

## 14. Bài tập tự đối chiếu

Dùng một bộ dữ liệu độc lập:

- C300 có plant P310 và storage location S001.
- O310 được mua cho P310 trong mô hình mua thuộc C300.
- S310 gán C300; distribution chain S310/10 được dùng P310; shipping point SP31 phù hợp.
- Nhận và lập hóa đơn mua 80 chiếc, giá 125.000 VND/chiếc.
- Bán, xuất và lập hóa đơn 20 chiếc, giá bán 200.000 VND/chiếc.
- Tồn đầu bằng không; giá vốn giữ 125.000 VND/chiếc; không thuế/phí/chênh lệch, chưa thanh toán/thu tiền.

Hãy trả lời trước khi xem phần đối chiếu:

1. Nêu bốn assignment cần có bằng chứng và giao dịch dùng để kiểm.
2. Tính tồn, giá trị tồn, GR/IR, phải trả, phải thu, doanh thu và giá vốn cuối chuỗi.
3. Nếu bút toán bán thuộc C100 thay vì C300, tổng tiền đúng có đủ để đạt không?
4. Ca âm O310 với plant không được phục vụ bị lỗi do thiếu dữ liệu vật tư. Có thể đánh dấu ca assignment đạt không?
5. Nếu chứng từ tự đổi sang plant hợp lệ khác rồi lưu được, đã chứng minh plant mục tiêu hợp lệ chưa?

### Tự đối chiếu

Ví dụ các bằng chứng cần có: P310 → C300 qua nhận có định giá; O310 → P310 qua đơn mua; S310/10 → P310 qua đơn bán/giao; SP31 ↔ P310 qua delivery. Có thể kiểm thêm storage location trong plant và S310 → C300 qua hóa đơn bán/kế toán.

```text
Giá trị nhận/hóa đơn mua = 80 × 125.000 = 10.000.000 VND.
Tồn cuối = 80 - 20 = 60 chiếc.
Giá trị tồn cuối = 60 × 125.000 = 7.500.000 VND.
GR/IR của phần đã khớp = 0.
Phải trả chưa thanh toán = Có 10.000.000 VND.

Doanh thu/phải thu = 20 × 200.000 = 4.000.000 VND.
Giá vốn = 20 × 125.000 = 2.500.000 VND.
```

Bút toán bán thuộc C100 không đạt phạm vi C300 của ca này, dù số tiền đúng. Cần truy lại tổ chức và mô hình thực tế, không dùng tổng tiền để bỏ qua sai công ty.

Ca âm lỗi do thiếu dữ liệu vật tư chưa chứng minh quan hệ assignment mục tiêu. Chứng từ tự đổi plant cũng không chứng minh plant ban đầu hợp lệ; phải đối chiếu tổ hợp cuối và thiết kế lại ca để kiểm đúng điều kiện.

## 15. Tiêu chí hoàn tất kiểm chứng

Assignment được kiểm chứng khi quan hệ cấu hình, tổ hợp trên chứng từ và kết quả vận hành/kế toán cùng phù hợp trong phạm vi đã nêu. Các ca âm cần thể hiện đúng giới hạn của quan hệ, thay vì chỉ tạo ra một lỗi bất kỳ.

Với bộ bằng chứng này, functional có thể giải thích vì sao một giao dịch hợp lệ, vì sao một tổ hợp không được chấp nhận và tác động đi vào đơn vị nào. Đó là cơ sở để bàn giao cấu trúc tổ chức cùng quy trình có thể vận hành và đối chiếu được giữa các phân hệ.