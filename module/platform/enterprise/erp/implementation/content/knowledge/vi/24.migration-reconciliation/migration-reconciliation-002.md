# Control total theo số lượng, số tiền và đơn vị tổ chức

## 1. Vì sao cần control total trong migration và đối soát ERP?

Khi chuyển dữ liệu sang ERP mới, một đợt nạp có thể kết thúc với trạng thái kỹ thuật thành công nhưng vẫn sai nghiệp vụ. Một số dòng bị bỏ qua, một đối tượng bị nạp hai lần, mã khách hàng bị ghép nhầm, số lượng tồn kho bị đổi đơn vị hoặc số dư được ghi hai lần qua cả khoản mở và tài khoản tổng hợp. Nếu chỉ nhìn thông báo batch hoàn tất hoặc tổng Nợ bằng tổng Có, các lỗi này có thể đi vào vận hành.

**Control total** là tập hợp các tổng kiểm soát được tính ở nguồn và đích theo cùng phạm vi, thời điểm, đơn vị đo và quy tắc. Các tổng này thường bao gồm số lượng bản ghi, số lượng vật lý, số tiền và phân bổ theo pháp nhân hoặc đơn vị tổ chức. **Reconciliation (đối soát)** là quá trình so sánh các tổng và chi tiết nguồn–đích, giải thích chênh lệch, xử lý ngoại lệ và lưu bằng chứng chấp nhận.

Control total trả lời câu hỏi “tổng thể có được bảo toàn không?”. Đối soát chi tiết trả lời “đúng đối tượng, đúng chứng từ, đúng đơn vị và đúng giá trị chưa?”. Hai lớp phải đi cùng nhau. Tổng phải thu 130 triệu có thể vẫn đúng sau khi hai khoản 80 và 50 triệu bị gán nhầm khách hàng; tổng Nợ/Có vẫn cân nhưng dữ liệu đích sai.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — control total phải được thiết kế từ kế hoạch migration, áp dụng trong mỗi lượt nạp thử, dùng làm gate cutover và tiếp tục vận hành sau khi mở hệ thống.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt control total, record count, quantity control, monetary control và đối soát theo đơn vị tổ chức.
2. Xác định grain, phạm vi, mốc chốt, đơn vị đo và công thức so sánh nguồn–đích.
3. Thiết kế control total theo pháp nhân, plant, kho, tài khoản, đối tác và nhóm dữ liệu.
4. Phát hiện lỗi mà tổng toàn cục không chỉ ra được bằng cách drill-down tới khóa đối tượng và chứng từ.
5. Xử lý lỗi mapping, thiếu trường, nạp lặp và chênh lệch có kiểm soát.
6. Đưa ra quyết định tiếp tục, hoãn hoặc khôi phục theo cửa sổ thời gian và bằng chứng.
7. Lập hồ sơ sign-off và bàn giao vận hành sau cutover.

## 2. Các khái niệm và phạm vi kiểm soát

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Record count | Số bản ghi hoặc đối tượng trong phạm vi | Số supplier, open item, tài sản |
| Distinct key count | Số khóa nguồn/đích duy nhất | Số mã khách hàng hoặc mã chứng từ |
| Quantity total | Tổng số lượng vật lý theo đơn vị đo | 100 chiếc, 2.500 kg |
| Monetary total | Tổng giá trị theo đồng tiền và loại giá trị | 130 triệu VND phải thu |
| Debit/credit control | Tổng Nợ và tổng Có theo sổ, kỳ, pháp nhân | Trial balance 350 triệu mỗi bên |
| Organizational control | Phân bổ tổng theo pháp nhân và đơn vị | VN01, plant PL1, kho K01 |
| Source-target reconciliation | So sánh cùng đối tượng ở nguồn và đích | AR-01 sang BP-A |
| Exception | Sai lệch chưa được giải quyết hoặc được chấp nhận có điều kiện | Mã nguồn chưa có mapping |
| Cutoff snapshot | Ảnh dữ liệu tại thời điểm chốt | Số dư nguồn lúc 20:00 ngày 30/09/2026 |

### 2.1. Control total không thay thế đối soát chi tiết

Ba cấp kiểm soát thường cần kết hợp:

- **Cấp tổng:** số dòng, tổng số lượng, tổng tiền, tổng Nợ/Có.
- **Cấp phân nhóm:** cùng các tổng đó nhưng chia theo pháp nhân, plant, kho, tài khoản, đối tác, loại tài sản hoặc đồng tiền.
- **Cấp đối tượng/chứng từ:** khóa nguồn, khóa đích, đối tác, số chứng từ, hạn thanh toán, số lượng, giá trị và trạng thái.

Nếu chỉ đối chiếu cấp tổng, lỗi hoán đổi hai khách hàng có thể không bị phát hiện. Nếu chỉ đối chiếu từng dòng mà không có control total, có thể bỏ sót cả một nhóm dữ liệu không được nạp. Vì vậy, cần đối chiếu từ tổng xuống chi tiết và quay lại tổng sau khi xử lý.

### 2.2. Xác định loại dữ liệu

Trước khi thiết kế control total, phân loại dữ liệu:

- Master data: business partner, material, chart of accounts, cost center, plant.
- Opening balance: số dư đầu kỳ theo tài khoản, pháp nhân và dimension.
- Open item: khoản phải thu/phải trả, hóa đơn chưa thanh toán, khoản mục cần tiếp tục xử lý.
- Inventory: số lượng, giá trị, kho, vị trí, lô/serial và trạng thái.
- Fixed assets: nguyên giá, hao mòn lũy kế, giá trị còn lại, ngày đưa vào sử dụng.
- Bank/cash: số dư đã đối chiếu, tài khoản ngân hàng và đồng tiền.
- Transaction/history: chứng từ lịch sử hoặc giao dịch đang dở dang trong phạm vi chuyển.

Không cộng lẫn các lớp dữ liệu có bản chất khác nhau. Ví dụ, số dư tổng hợp của tài khoản phải thu và các open item tạo nên số dư đó là hai cách biểu diễn cùng một giá trị; nếu nạp cả hai như hai số dư độc lập thì sẽ ghi trùng.

## 3. Thiết kế control total theo grain

**Grain** là mức chi tiết của một dòng dữ liệu hoặc một tổng kiểm soát. Nếu nguồn tính theo từng hóa đơn nhưng đích tính theo từng khách hàng, cần quy định phép tổng hợp và cách truy ngược.

### 3.1. Chốt grain trước khi tính

| Miền | Grain chi tiết khuyến nghị | Grain tổng kiểm soát |
|---|---|---|
| AR/AP | Một open item theo chứng từ và dòng | Pháp nhân + đối tác + đồng tiền + tài khoản |
| Inventory | Material + plant + storage location + batch/serial + trạng thái | Plant + kho + material group + UoM |
| Fixed assets | Một tài sản hoặc thành phần tài sản theo sổ | Pháp nhân + asset class + tài khoản |
| Bank | Tài khoản ngân hàng + đồng tiền + ngày chốt | Pháp nhân + bank account + currency |
| GL | Tài khoản + pháp nhân + ledger + currency + kỳ + dimension | Pháp nhân + ledger + tài khoản + kỳ |
| Master data | Một định danh nguồn và một định danh đích | Loại đối tượng + pháp nhân + trạng thái |

### 3.2. Không so sánh khác phạm vi

Nguồn và đích phải dùng cùng:

- Mốc thời gian và múi giờ.
- Pháp nhân, sổ, plant, kho và trạng thái đối tượng.
- Loại chứng từ, kỳ hạch toán và loại số dư.
- Đồng tiền, đơn vị tính, quy tắc quy đổi và độ chính xác.
- Quy tắc bao gồm/loại trừ bản ghi hủy, đảo, inactive, pending hoặc test.
- Phiên bản mapping và quy tắc chuyển đổi.

Ví dụ, tổng tồn kho nguồn tại 20:00 ngày 30/09 không thể so trực tiếp với tổng đích sau khi đã mở giao dịch và nhập thêm đơn ngoại tuyến. Phải giữ ảnh chốt 20:00 riêng, rồi lập một đối soát biến động sau chốt.

## 4. Control total theo số lượng bản ghi

Record count giúp phát hiện bản ghi bị mất, nạp lặp hoặc bị từ chối. Tuy nhiên, số dòng bằng nhau không có nghĩa là cùng đối tượng.

### 4.1. Những số đếm cần theo dõi

- Tổng số bản ghi trích xuất từ nguồn.
- Số bản ghi đủ điều kiện chuyển.
- Số bản ghi được nạp thành công.
- Số bản ghi bị từ chối và số bản ghi đang chờ.
- Số khóa nguồn duy nhất và số khóa đích duy nhất.
- Số bản ghi trùng theo khóa nghiệp vụ.
- Số bản ghi được biến đổi, gộp, tách hoặc loại khỏi phạm vi.
- Số bản ghi có liên kết nguồn–đích và số bản ghi không có liên kết.

### 4.2. Công thức đối chiếu số lượng

**Count variance** = số bản ghi đích tương ứng − số bản ghi nguồn đủ điều kiện.

Với đối tượng phải chuyển một-một, variance theo khóa phải bằng 0. Nếu một nguồn được gộp hoặc tách hợp lệ, không so số dòng thô; phải so theo quy tắc mapping và chứng minh quan hệ nguồn–đích.

Một bảng tổng hợp nên có:

| Chỉ số | Nguồn | Đích | Chênh lệch | Điều kiện |
|---|---:|---:|---:|---|
| Bản ghi đủ điều kiện | 1.000 | 1.000 | 0 | Cùng phạm vi |
| Nạp thành công | 1.000 | 998 | -2 | Hai dòng reject |
| Khóa duy nhất | 1.000 | 998 | -2 | Kiểm tra duplicate |
| Bản ghi bị từ chối | 0 | 2 | +2 | Có error code và owner |

Số liệu là ví dụ. Không gộp bản ghi bị từ chối vào thành công chỉ vì tổng số lượng sau xử lý cuối cùng bằng nguồn. Cần chứng minh từng dòng đã được xử lý hoặc có exception được duyệt.

### 4.3. Count theo nhóm tổ chức và trạng thái

Số lượng cần được chia theo pháp nhân, plant, kho, loại đối tượng hoặc trạng thái khi những chiều này ảnh hưởng đến xử lý. Ví dụ, 100 tài sản của VN01 không thể bù cho 100 tài sản bị thiếu ở VN02 chỉ vì tổng tập đoàn bằng nhau.

## 5. Control total theo số lượng vật lý

Số lượng vật lý thường có trong tồn kho, sản xuất, lô hàng, serial, đơn hàng và tài sản đo đếm. Không được cộng số lượng thuộc các đơn vị đo khác nhau thành một tổng không có ý nghĩa.

### 5.1. Đơn vị tính và quy đổi

Mỗi tổng quantity cần ghi:

- Material hoặc nhóm vật tư.
- Base UoM và transaction UoM.
- Hệ số chuyển đổi, độ chính xác và quy tắc làm tròn.
- Plant, storage location, bin, batch, serial và stock status nếu có.
- Dấu số lượng: nhập, xuất, trả, đảo hoặc điều chỉnh.
- Mốc snapshot và trạng thái chứng từ.

Ví dụ 100 chiếc × 600.000 đồng/chiếc có số lượng 100 chiếc và giá trị 60 triệu đồng. Không được đổi 100 chiếc thành 100 kg nếu không có hệ số quy đổi được duyệt.

### 5.2. Kiểm soát tồn kho

Với mỗi tổ hợp material/plant/kho/lô/trạng thái, so:

1. Số lượng nguồn tại thời điểm chốt.
2. Số lượng đích sau load.
3. Giá trị tồn nguồn và giá trị tồn đích theo cùng phương pháp định giá.
4. Đơn vị tính và conversion.
5. Các movement đang mở, hàng đang chuyển và giao dịch chưa post.

Tổng số lượng có thể bằng nhau nhưng vẫn sai nếu hàng bị chuyển nhầm kho, nhầm lô hoặc nhầm trạng thái chất lượng. Do đó, control total theo quantity phải có drill-down theo các chiều cần thiết.

### 5.3. Quantity variance

**Quantity variance** = quantity đích quy về cùng UoM − quantity nguồn.

Với serial/lot cần truy vết, thường yêu cầu khớp chính xác từng định danh. Với hàng rời, tolerance chỉ được áp dụng khi có quy tắc đo lường, cân, quy đổi hoặc làm tròn được phê duyệt; không tự đặt tolerance để làm cho báo cáo pass.

## 6. Control total theo số tiền

Monetary control phải phân biệt loại giá trị, đồng tiền, dấu Nợ/Có, thời điểm và phương pháp quy đổi.

### 6.1. Các lớp giá trị

- Giá trị chứng từ gốc.
- Giá trị ghi sổ theo đồng tiền pháp nhân.
- Giá trị theo đồng tiền tập đoàn.
- Số dư đầu kỳ.
- Phát sinh trong kỳ.
- Số dư cuối kỳ.
- Nguyên giá, hao mòn lũy kế và giá trị còn lại của tài sản.
- Giá trị tồn kho theo phương pháp định giá.
- Số dư open item và số dư tài khoản kiểm soát.

Không cộng giá trị ở các đồng tiền khác nhau nếu chưa quy đổi theo tỷ giá và ngày tỷ giá đã được thống nhất. Không so giá trị còn lại tài sản với nguyên giá hoặc số dư tài khoản GL mà không tính hao mòn lũy kế.

### 6.2. Công thức tiền tệ

**Monetary variance** = giá trị đích − giá trị nguồn sau khi cùng đồng tiền, cùng phạm vi và cùng quy tắc làm tròn.

Đối với sổ cái, kiểm tra riêng:

- Tổng Nợ.
- Tổng Có.
- Số dư Nợ/Có theo tài khoản.
- Số dư theo pháp nhân, ledger, kỳ và currency.
- Tài khoản kiểm soát với subledger.

Trial balance cân bằng chỉ chứng minh tổng Nợ bằng tổng Có trong phạm vi báo cáo; không chứng minh tài khoản, đối tác, kỳ hay dimension đã đúng.

### 6.3. Tolerance và làm tròn

Tolerance phải được quy định trước:

- Theo đồng tiền và số chữ số thập phân.
- Theo loại giao dịch hoặc phương pháp quy đổi.
- Theo cách làm tròn ở từng dòng hay tổng cuối.
- Theo ngưỡng trọng yếu và chính sách tài chính.

Không áp dụng một tolerance tiền chung cho mọi tài khoản. Đối với open item phải thu/phải trả trong bài kiểm tra, yêu cầu là không có lệch khóa, số lượng hay tiền ở bất kỳ khoản mở nào; không dùng tolerance để che khoản bị gán nhầm đối tác.

## 7. Control total theo đơn vị tổ chức

Tổng toàn công ty có thể đúng nhưng phân bổ giữa pháp nhân, plant, kho hoặc trung tâm chi phí sai. Vì vậy, phải kiểm tra theo tổ chức và chiều phân tích.

### 7.1. Các chiều thường dùng

| Chiều | Control total có thể áp dụng |
|---|---|
| Legal entity/company code | Số bản ghi, số dư, Nợ/Có theo pháp nhân |
| Ledger | Số dư và phát sinh theo sổ |
| Plant | Số lượng và giá trị tồn kho, sản lượng |
| Storage location/warehouse | Tồn theo kho và trạng thái |
| Cost center | Chi phí theo đơn vị chịu trách nhiệm |
| Profit center | Doanh thu, chi phí và kết quả quản trị |
| Segment/business unit | Doanh thu, chi phí hoặc tài sản theo phân khúc |
| Customer/supplier | Số lượng và giá trị công nợ theo đối tác |
| Intercompany partner | Số dư hai đầu và giao dịch nội bộ |

### 7.2. Phân rã theo cây tổ chức

Control total cấp trên phải bằng tổng các đơn vị con nếu hierarchy và phạm vi giống nhau. Ví dụ:

| Pháp nhân | Plant/kho | Tồn kho (triệu VND) |
|---|---|---:|
| VN01 | PL1/K01 | 60 |
| VN01 | PL1/K02 | 25 |
| VN01 | PL2/K03 | 15 |
| **VN01 tổng** | | **100** |

Nếu một kho không được gán vào plant hoặc một plant không thuộc pháp nhân đúng, tổng cấp tập đoàn vẫn có thể khớp. Cần kiểm tra cả quan hệ cha/con, mã tổ chức, hiệu lực và mapping.

### 7.3. Không dùng dimension mặc định để che thiếu dữ liệu

Nếu cost center bắt buộc mà nguồn không có, đưa dòng vào exception hoặc derive từ nguồn có thẩm quyền. Không gán tất cả về một cost center chung chỉ để tổng theo đơn vị khớp. Một tổng hợp đúng nhưng trách nhiệm chi phí sai vẫn là lỗi mapping.

## 8. Bộ control total tối thiểu theo miền dữ liệu

| Miền | Count | Quantity | Monetary | Organizational/detail |
|---|---|---|---|---|
| AR | Số open item, khóa chứng từ duy nhất | Không áp dụng thường xuyên | Số dư theo item và tổng AR | Pháp nhân, customer, due date, account |
| AP | Số open item, invoice key | Không áp dụng thường xuyên | Số dư theo supplier và tổng AP | Pháp nhân, supplier, currency, due date |
| Inventory | Số material/location/lot | Quantity theo UoM | Giá trị tồn theo valuation | Plant, kho, bin, batch, status |
| Fixed assets | Số asset/subasset | Số lượng nếu quản lý hiện vật | Gross, accumulated depreciation, net book value | Pháp nhân, asset class, cost center |
| Bank | Số bank account/statement item | Không áp dụng | Số dư theo currency và bank account | Pháp nhân, ngân hàng, currency |
| GL | Số account và journal | Không áp dụng | Debit, credit, balance | Entity, ledger, period, dimensions |
| Master data | Số source ID/target ID | Không áp dụng | Không áp dụng | Entity, status, owner, hierarchy |

Mỗi miền cần chỉ định control owner. Tài chính chịu trách nhiệm số dư và tài khoản; kho chịu trách nhiệm số lượng/vị trí; chủ dữ liệu chịu trách nhiệm định danh và quan hệ; IT/migration team chịu trách nhiệm log kỹ thuật và liên kết batch.

## 9. Thiết kế control sheet và công thức đối soát

Một control sheet phải cho người kiểm tra biết đang so cái gì, theo phạm vi nào, dữ liệu lấy lúc nào và ai xác nhận.

### 9.1. Trường tối thiểu

| Trường | Nội dung |
|---|---|
| Control ID | Mã kiểm soát |
| Migration run/batch ID | Lượt chạy và batch liên quan |
| Data domain | AR, AP, inventory, FA, bank, GL… |
| Source/target system | Hệ thống và môi trường |
| Snapshot timestamp/timezone | Thời điểm chốt |
| Scope | Entity, ledger, plant, warehouse, account, partner… |
| Grain | Mức chi tiết của phép kiểm |
| Measure | Record count, quantity, amount, debit/credit… |
| UoM/currency | Đơn vị đo hoặc đồng tiền |
| Source value | Tổng nguồn |
| Target value | Tổng đích |
| Variance | Chênh lệch đích trừ nguồn |
| Tolerance | Ngưỡng được phê duyệt |
| Status | Pass, fail, pending, exception approved |
| Owner/reviewer | Người lập, kiểm tra và ký |
| Evidence | Query/report, file, log, checksum, document IDs |

### 9.2. Ví dụ control sheet

| Control ID | Phạm vi | Measure | Nguồn | Đích | Variance | Kết quả |
|---|---|---|---:|---:|---:|---|
| CT-AR-01 | CT09 / toàn bộ AR | Amount, triệu VND | 130 | 130 | 0 | Tổng pass, cần đối chiếu partner |
| CT-AR-02 | BP-A | Amount, triệu VND | 80 | 50 | -30 | Fail |
| CT-AR-03 | BP-B | Amount, triệu VND | 50 | 80 | +30 | Fail |
| CT-INV-01 | PL1/K01/M01/L01 | Quantity, chiếc | 100 | 100 | 0 | Pass nếu khóa vị trí cũng khớp |
| CT-INV-02 | Cùng tổ hợp tồn kho | Amount, triệu VND | 60 | 60 | 0 | Pass |

Đây là ví dụ minh họa lỗi hoán đổi khách hàng. Tổng AR bằng nhau không làm CT-AR-02 và CT-AR-03 pass. Không ký đối soát chỉ dựa vào CT-AR-01.

### 9.3. Công thức và trạng thái

- Variance = Target − Source.
- Absolute variance = trị tuyệt đối của Variance.
- Pass = variance nằm trong tolerance và các kiểm tra khóa/quan hệ bắt buộc đều đạt.
- Fail = variance vượt tolerance hoặc khóa/quan hệ bắt buộc sai.
- Pending = thiếu dữ liệu hoặc bằng chứng để kết luận.
- Exception approved = có phê duyệt ngoại lệ, owner, hạn và kiểm soát bù; không được đổi nhãn thành Pass.

Với control theo số dòng, thường yêu cầu variance bằng 0 đối với các khóa phải chuyển một-một. Với tiền và số lượng, tolerance chỉ áp dụng theo quy tắc được duyệt. Một khóa đối tượng sai vẫn là Fail dù variance tiền tổng bằng 0.

## 10. Quy trình đối soát nguồn–đích

### Bước 1 — Đóng phạm vi và mốc chốt

Chốt ngày giờ, múi giờ, pháp nhân, sổ, kỳ, plant/kho, trạng thái chứng từ và hệ thống nguồn/đích. Xác định rõ giao dịch nào phát sinh sau cutoff.

### Bước 2 — Bảo toàn dữ liệu nguồn

Lưu snapshot, tổng số bản ghi, tổng số lượng, tổng tiền và log trích xuất. Ghi query/version, người chạy, timestamp và checksum nếu quy trình hỗ trợ. Giữ bản nguồn chỉ đọc để có thể chạy lại phép so sánh.

### Bước 3 — Kiểm tra mapping và dữ liệu chủ

Đối chiếu source key–target key, đối tác, pháp nhân, tài khoản, plant, kho, UoM và trạng thái. Kiểm tra required field và hiệu lực của master trước khi nạp giao dịch phụ thuộc.

### Bước 4 — Nạp theo thứ tự phụ thuộc

Thông thường cần master/reference data trước, sau đó là cấu trúc tổ chức, tài khoản/dimension, số dư và open item theo thiết kế. Trình tự chính xác phải theo phương án migration và quan hệ tham chiếu của ERP.

### Bước 5 — Lấy control total đích

Chạy cùng phép đo trên đích sau khi batch hoàn tất. Không lấy báo cáo khi còn job hoặc interface đang ghi dữ liệu vào cùng phạm vi mà không đánh dấu thời điểm.

### Bước 6 — So sánh cấp tổng và phân nhóm

So record count, quantity, monetary, debit/credit và phân rã theo tổ chức. Chênh lệch cấp tổng phải được phân rã xuống nhóm, rồi tới bản ghi.

### Bước 7 — Đối soát từng đối tượng

Với open item, kiểm tra source ID, target partner, document number, due date, currency, amount, account và status. Với inventory, kiểm tra material, plant, storage location, batch/serial, UoM, quantity và valuation.

### Bước 8 — Xử lý ngoại lệ

Phân loại thiếu, thừa, trùng, sai mapping, sai UoM, sai currency, sai đơn vị tổ chức, sai ngày hiệu lực và lỗi giao diện. Gán owner, mức độ, thời hạn và quyết định sửa.

### Bước 9 — Chạy lại và xác minh

Sau sửa, chạy lại cùng control set và giữ cả kết quả trước/sau. Đảm bảo không nạp trùng hoặc xóa mất log của lượt lỗi.

### Bước 10 — Sign-off

Chủ dữ liệu, chủ quy trình, tài chính/kho và migration lead xác nhận phần thuộc trách nhiệm; controller ký số dư tài chính; trưởng vận hành xác nhận khả năng phục hồi và cửa sổ vận hành.

## 11. Phân biệt lỗi tổng, lỗi phân bổ và lỗi khóa

| Dạng lỗi | Dấu hiệu | Ví dụ | Kiểm tra cần làm |
|---|---|---|---|
| Missing | Đích thiếu bản ghi/giá trị | Một open item không được nạp | Count và anti-join theo source key |
| Extra/duplicate | Đích thừa hoặc lặp | Retry tạo hai chứng từ | Distinct key, idempotency, batch log |
| Value mismatch | Đúng đối tượng nhưng sai tiền/số lượng | AR-01 có 79 thay vì 80 | So từng item, currency, UoM, rounding |
| Key swap | Tổng đúng nhưng sai đối tượng | AR-01 và AR-02 đổi BP | So source key–target partner |
| Org allocation mismatch | Tổng toàn cục đúng nhưng sai đơn vị | Tồn kho vào nhầm plant | Drill-down theo entity/plant/warehouse |
| Double count | Một giá trị được nạp ở hai lớp | Open AR và summary AR cùng tạo số dư | Kiểm tra phương pháp opening balance |
| Timing mismatch | Nguồn và đích khác mốc | Giao dịch sau cutoff đã vào đích | Tách snapshot và post-cutoff movements |
| UoM/currency mismatch | Tổng không so được | kg so với chiếc; USD so với VND | Quy đổi theo rule và lưu tỷ giá |

## 12. Đối soát open item với tài khoản kiểm soát

Open item cần được kiểm tra ở hai cấp:

1. Chi tiết từng khoản: đối tác, chứng từ, hạn thanh toán, currency, số tiền, trạng thái và tài khoản.
2. Tổng theo đối tác/tài khoản/pháp nhân: tổng open item phải khớp số dư tài khoản kiểm soát GL theo cùng phạm vi.

Nếu load từng open item vào subledger và hệ thống tự tạo số dư tài khoản kiểm soát, không nạp thêm số dư tổng hợp của cùng khoản phải thu/phải trả. Nếu phương án migration chỉ nạp opening balance tổng hợp, cần xác định cách lưu chi tiết lịch sử và không giả lập open item lần thứ hai.

Với khoản mở có ngày đến hạn, không chỉ kiểm tra tổng tiền. Ngày due date quyết định aging, thu hồi công nợ và ưu tiên thanh toán. Một khoản 80 triệu bị gán nhầm khách hàng hoặc hạn thanh toán có thể làm sai hành động kinh doanh dù tổng AR không đổi.

## 13. Đối soát tồn kho và tài sản

### 13.1. Tồn kho

Control total tồn kho cần kiểm tra cả số lượng và giá trị:

- Số lượng theo material, plant, storage location, batch/serial và stock status.
- UoM và hệ số quy đổi.
- Giá trị theo valuation area, valuation class và phương pháp định giá.
- Hàng đang chuyển, hàng gửi gia công, hàng giữ hộ và hàng bị block.
- Tài khoản tồn kho và tài khoản đối ứng theo mapping.

Tổng giá trị tồn có thể đúng nhưng quantity ở kho sai; quantity có thể đúng nhưng valuation class hoặc tài khoản GL sai. Vì vậy, kiểm soát số lượng và tiền riêng biệt rồi đối chiếu quan hệ giữa chúng.

### 13.2. Tài sản cố định

Với mỗi tài sản, kiểm tra:

- Asset ID nguồn và target asset ID.
- Pháp nhân, asset class, cost center và location.
- Nguyên giá (gross cost).
- Hao mòn lũy kế (accumulated depreciation).
- Giá trị còn lại (net book value).
- Ngày vốn hóa, ngày đưa vào sử dụng và thời gian khấu hao.
- Tài khoản nguyên giá, hao mòn và chi phí khấu hao.

Giá trị còn lại bằng nguyên giá trừ hao mòn lũy kế theo ví dụ cơ bản. Không nạp cả net book value như một số dư mới vào GL trong khi nguyên giá và hao mòn lũy kế đã được nạp riêng; phải theo thiết kế migration và đối soát với asset subledger.

## 14. Đối soát ngân hàng và dòng tiền

Số dư tiền gửi cần đối chiếu giữa:

- Số dư tài khoản ngân hàng trong ERP.
- Sao kê ngân hàng tại mốc chốt.
- Giao dịch đang chuyển, chưa hạch toán hoặc chưa đối chiếu.
- Đồng tiền và tài khoản pháp nhân.
- Số dư GL và tài khoản ngân hàng liên quan.

Một số dư đã đối chiếu sao kê là bằng chứng mạnh hơn một giá trị master đơn thuần. Tuy nhiên, vẫn cần lưu ngày sao kê, ngày giá trị, ngày post và giao dịch đang treo. Giao dịch thu thử trong môi trường kiểm thử phải được tách khỏi snapshot chốt nguồn và không đưa vào biên bản số dư cutover.

## 15. Quản lý cutoff, giao dịch phát sinh sau chốt và offline transaction

Cutoff tạo ra ranh giới giữa số liệu nguồn đã chụp và giao dịch phát sinh sau thời điểm chốt. Nếu không quản lý ranh giới này, cùng một giao dịch có thể bị bỏ sót hoặc nạp hai lần.

### 15.1. Quy tắc cutoff

- Ghi rõ ngày giờ, timezone và người xác nhận.
- Dừng hoặc kiểm soát batch, interface, người dùng và giao dịch nền theo kế hoạch.
- Chụp số dư, open item, tồn kho và trạng thái queue.
- Ghi lại giao dịch đang xử lý hoặc chưa commit.
- Lập danh sách giao dịch phát sinh sau cutoff.
- Quy định hệ thống nào được phép tiếp nhận giao dịch trong thời gian chuyển đổi.

### 15.2. Offline transaction

Đơn ngoại tuyến phát sinh sau cutoff không thuộc snapshot nguồn tại thời điểm chốt. Phải ghi nhận ID, thời điểm, hệ thống phát sinh, người tạo, trạng thái và quy tắc nhập lại. Khi hệ thống được chọn mở giao dịch, đơn chỉ được nhập một lần trên một hệ thống có thẩm quyền; sau đó đối soát trạng thái nguồn–đích và loại nó khỏi control total của snapshot ban đầu.

Không cộng một giao dịch sau cutoff vào cả số dư nguồn chốt và số dư đích đã load. Cũng không bỏ qua giao dịch chỉ vì nó phát sinh trong thời gian offline. Cần một post-cutoff register riêng.

## 16. Reconciliation exception register

Mỗi sai lệch cần được quản lý như một hồ sơ có thể truy vết.

| Trường | Nội dung |
|---|---|
| Exception ID | Mã lỗi duy nhất |
| Run/batch ID | Lượt migration phát hiện lỗi |
| Source key / target key | Khóa hai đầu |
| Domain / entity | Miền dữ liệu và pháp nhân |
| Control ID | Quy tắc tổng kiểm soát bị ảnh hưởng |
| Expected / actual | Giá trị mong đợi và thực tế |
| Variance | Chênh lệch |
| Error type | Missing, duplicate, key swap, value, org, timing… |
| Severity | Critical, High, Medium, Low |
| Root cause | Nguyên nhân đã xác nhận hoặc giả thuyết |
| Owner / due date | Người xử lý và hạn |
| Action / approval | Cách sửa và người phê duyệt |
| Retest evidence | Kết quả chạy lại |
| Closure/sign-off | Người xác nhận và ngày đóng |

Không đóng exception chỉ vì tổng số liệu sau khi điều chỉnh bằng nguồn. Phải xác minh từng đối tượng, bằng chứng và tác động tới báo cáo/quy trình.

## 17. Quyết định tiếp tục, hoãn hoặc khôi phục

Cutover có giới hạn thời gian. Quyết định không chỉ dựa vào việc đội kỹ thuật có thể hoàn tất sửa lỗi, mà còn dựa vào thời gian kiểm chứng, cửa sổ khôi phục, khả năng vận hành và sign-off nghiệp vụ.

### 17.1. Các điều kiện cần xem

- Số dư và control total đã pass theo ngưỡng.
- Không còn lỗi khóa đối tượng, số lượng hoặc tiền ở open item trọng yếu.
- Phân quyền, kết nối, batch và interface đã kiểm tra.
- Có thời gian đủ để kiểm chứng sau sửa.
- Cửa sổ rollback/restore và thời gian dự phòng còn đủ.
- Chủ nghiệp vụ, tài chính, kho và vận hành sẵn sàng ký.
- Có nhân sự trực và đầu mối escalation sau mở hệ thống.

### 17.2. Tính mốc quyết định cuối

Nếu hạn phải khôi phục hệ thống là T, thời gian khôi phục là R, xác minh sau khôi phục là V và dự phòng là B:

**Mốc quyết định cuối = T − R − V − B.**

Khi đã tới mốc này mà chưa có bằng chứng đủ để tiếp tục, phải bắt đầu phương án khôi phục/hoãn theo playbook. Không chờ tới thời điểm dự kiến hoàn tất sửa lỗi nếu khi đó không còn cửa sổ để khôi phục và xác minh.

### 17.3. Điều kiện go/no-go

**Go** chỉ khi các control critical đạt, ngoại lệ còn lại được chấp nhận đúng thẩm quyền, các đội đã xác nhận sẵn sàng và khả năng phục hồi được chứng minh.

**No-go/defer** khi số liệu chưa được ký, lỗi mapping làm sai đối tượng, không đủ thời gian xác minh, cửa sổ phục hồi không còn đủ hoặc đội vận hành không xác nhận sẵn sàng.

Quyết định phải ghi người có thẩm quyền, thời điểm, bằng chứng, phương án, người chịu trách nhiệm và điều kiện đánh giá lại.

## 18. Hồ sơ bằng chứng và sign-off

Một bộ hồ sơ đối soát hoàn chỉnh nên có:

- Snapshot nguồn tại cutoff và thông tin trích xuất.
- Snapshot đích sau từng lượt load.
- Control sheet theo count, quantity, amount và organization.
- Mapping version và log biến đổi.
- Batch/run ID, số dòng thành công/reject/pending.
- Danh sách source key–target key.
- Exception register và kết quả retest.
- Trial balance, subledger reconciliation và báo cáo tồn/tài sản/ngân hàng.
- Quyết định go/no-go hoặc rollback.
- Biên bản sign-off theo vai trò và checklist mở lại vận hành.

### Vai trò ký xác nhận

| Vai trò | Xác nhận |
|---|---|
| Trưởng tài chính/controller | Công nợ, tài khoản, số dư và trial balance |
| Trưởng kho | Số lượng, vị trí, trạng thái và giá trị tồn |
| Asset/accounting owner | Nguyên giá, hao mòn và giá trị còn lại |
| Data owner | Định danh, mapping và quan hệ đối tượng |
| Migration lead | Batch, log, số dòng và quy trình đối soát |
| Trưởng vận hành | Thời gian, kết nối, phân quyền, nhân sự và khả năng phục hồi |
| Ban chỉ đạo | Quyết định cuối về go/no-go/hoãn |

Không thay thế chữ ký nghiệp vụ bằng log kỹ thuật. Log cho biết hệ thống đã làm gì; owner nghiệp vụ xác nhận kết quả có đúng và được chấp nhận hay không.

## 19. Kịch bản SIT/UAT cho control total

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| CT-COUNT-01 | Nạp tập dữ liệu có số dòng đã biết | Count nguồn/đích và reject khớp |
| CT-COUNT-02 | Gửi lại cùng message/batch | Không tạo bản ghi trùng |
| CT-COUNT-03 | Thiếu một source key | Phát hiện missing theo khóa |
| CT-AR-01 | Hai open item đổi nhầm partner nhưng tổng tiền giữ nguyên | Control theo partner fail |
| CT-AR-02 | Open item thiếu trường bắt buộc | Dòng bị reject; không tự tạo partner sai |
| CT-AR-03 | So due date và currency | Khớp từng khoản mở |
| CT-INV-01 | Cùng quantity nhưng sai storage location | Control theo kho fail |
| CT-INV-02 | Sai UoM conversion | Quantity variance được phát hiện |
| CT-FA-01 | Gross cost/accumulated depreciation/net book value | Ba giá trị đối soát đúng, không double count |
| CT-BANK-01 | Số dư ngân hàng so với sao kê | Khớp theo account/currency/cutoff |
| CT-GL-01 | Trial balance cân nhưng sai dimension | Tổng pass, control theo dimension fail |
| CT-GL-02 | Load open items và summary balance cùng lúc | Phát hiện double count |
| CT-ORG-01 | Tổng tập đoàn đúng nhưng phân bổ sai entity | Control theo pháp nhân fail |
| CT-CUTOFF-01 | Giao dịch sau cutoff | Không nhập vào snapshot; theo dõi riêng |
| CT-REC-01 | Sửa lỗi và chạy lại | Một dòng đúng mỗi source key, log R1/R2 được giữ |
| CT-DR-01 | Khôi phục môi trường thử | Thời gian và dữ liệu phục hồi đạt kế hoạch |

Negative test phải xác nhận hệ thống từ chối hoặc đưa vào exception có mã lỗi, owner và bằng chứng. Một batch kết thúc với status Success nhưng có reject chưa được xử lý không phải là đối soát pass.

## 20. Tình huống thực hành CD-09: diễn tập chuyển đổi và quyết định vận hành

### 20.1. Phạm vi và giả định

Công ty **CT09** dùng VND. Múi giờ là giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Tất cả số tiền dưới đây tính bằng **triệu đồng**. Bộ số dùng để kiểm tra di chuyển đối tượng khi triển khai mới hoặc đối chiếu trước/sau chuyển đổi.

Hai phương án thử có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Mỗi lượt phải có run ID và bằng chứng riêng. Nếu cần chạy lại, dùng thủ tục reset hoặc đảo hợp lệ trong môi trường thử đã được thiết kế để đặt lại; không nạp chồng dữ liệu lên cùng số dư.

### 20.2. Dữ liệu nguồn tại thời điểm chốt

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Các khóa nguồn và khóa đích là dữ liệu giả định của bài tập. AR-01 và AR-02 là hai khoản mở riêng biệt; hạn thanh toán phải được giữ đúng để báo cáo aging và nhắc nợ đúng khách hàng.

### 20.3. Bảng cân đối thử nguồn

Bên Nợ:

| Khoản mục | Giá trị |
|---|---:|
| Phải thu AR-01 + AR-02 | 130 |
| Tồn kho | 60 |
| Nguyên giá tài sản cố định | 120 |
| Tiền gửi | 40 |
| **Tổng Nợ** | **350** |

Bên Có:

| Khoản mục | Giá trị |
|---|---:|
| Hao mòn lũy kế | 30 |
| Phải trả AP-01 | 70 |
| Vốn | 250 |
| **Tổng Có** | **350** |

Tài sản cố định có giá trị còn lại 90 = nguyên giá 120 − hao mòn lũy kế 30. Dòng 90 là giá trị còn lại dùng để mô tả tài sản; không ghi thêm 90 vào sổ cái. Nếu nhập open item đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

### 20.4. Kiểm tra control total ban đầu

| Control | Nguồn | Đích mong đợi | Điều kiện |
|---|---:|---:|---|
| Số open item AR | 2 | 2 | Đúng hai khóa AR-01, AR-02 |
| Tổng AR | 130 | 130 | Đồng thời khớp từng BP |
| Số open item AP | 1 | 1 | BP-C, chưa thanh toán |
| Tổng AP | 70 | 70 | Khớp tài khoản kiểm soát |
| Tồn kho | 100 chiếc | 100 chiếc | PL1/K01/M01/L01 |
| Giá trị tồn kho | 60 | 60 | Triệu VND |
| Tài sản gross | 120 | 120 | TS-01 |
| Hao mòn lũy kế | 30 | 30 | TS-01 |
| Giá trị còn lại | 90 | 90 | Không nạp thêm như số dư GL |
| Tiền gửi | 40 | 40 | NH-01, đã đối chiếu sao kê |
| Tổng Nợ/Tổng Có | 350/350 | 350/350 | Cùng phạm vi sổ và pháp nhân |

Các tổng trên là điều kiện cấp tổng. Với AR còn phải kiểm tra BP-A = 80 và BP-B = 50, ngày đến hạn, khách hàng và tài khoản trước khi ký.

### 20.5. Lỗi phải tái hiện ở lượt R1

Ở lượt **R1**, bước chuẩn hóa sai đã rút hai mã khách hàng A-09 và B-09 thành cùng khóa 09. Bảng mapping được sửa tay nhưng ghép nhầm:

- AR-01 (80, khách A-09) sang BP-B thay vì BP-A.
- AR-02 (50, khách B-09) sang BP-A thay vì BP-B.

Sau nạp, tổng AR vẫn là 130 và tổng Nợ/Có vẫn cân. Nhưng đối soát theo đối tác cho kết quả:

| Đối tác | Nguồn đúng | Đích sau R1 | Variance đích − nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng** | **130** | **130** | **0** |

R1 có hai khoản phải thu và tổng tiền đúng, nhưng khách hàng bị hoán đổi. Khoản 80 triệu đã quá hạn thuộc A-09/BP-A lại xuất hiện dưới BP-B; khoản 50 triệu chưa đến hạn thuộc B-09/BP-B lại xuất hiện dưới BP-A. Đây là lỗi **key swap / allocation mismatch**, không phải lỗi tổng tiền.

Kết luận R1: tổng AR và trial balance có thể pass ở cấp toàn cục, nhưng control theo partner, source key, due date và customer fail. Không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử. Không ký số liệu R1.

### 20.6. Sửa lỗi và chạy R2

Giữ nguyên nhật ký R1. Đánh dấu hai dòng sai, sửa bảng mapping và dùng thủ tục reset hoặc đảo hợp lệ trong môi trường thử trước lượt R2. Không nạp chồng hai khoản mới lên hai khoản đã có.

Chạy lại cùng đầu vào ở **R2** phải cho đúng một dòng đích cho mỗi khóa nguồn:

| Khóa nguồn | Khách nguồn | Khóa đích đúng | Giá trị | Hạn thanh toán | Kết quả mong đợi |
|---|---|---|---:|---|---|
| AR-01 | A-09 | BP-A | 80 | 25/09, quá hạn | Một open item đúng BP-A |
| AR-02 | B-09 | BP-B | 50 | 12/10, chưa đến hạn | Một open item đúng BP-B |

Sau R2, kiểm tra theo đối tác, chứng từ, hạn thanh toán và tài khoản. Xác nhận count = 2, tổng = 130, không có duplicate, không mất liên kết nguồn–đích và aging đúng. Giữ log R1 và R2 để chứng minh lỗi được phát hiện, sửa và chạy lại.

### 20.7. Nhánh thử riêng: thiếu trường bắt buộc của BP-B

Trong một nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra validation. Đối tượng/giao dịch phụ thuộc phải bị từ chối và ghi rõ lỗi; không tự map sang BP-A hoặc tạo một partner thay thế. Sau khi bổ sung dữ liệu đúng và được duyệt, chạy lại theo thứ tự phụ thuộc.

Đây là nhánh kiểm thử negative riêng, không cộng vào số liệu của lượt R2 đúng. Ghi riêng run ID, error code, bản ghi bị reject, người sửa, người phê duyệt và kết quả nạp lại.

### 20.8. Thử thu tiền sau R2 trong bản sao riêng

Trong **bản sao sau R2**, thử thu 20 triệu cho AR-01:

- AR-01 tại BP-A giảm từ 80 còn 60.
- AR-02 tại BP-B vẫn là 50.
- Tiền gửi tăng từ 40 lên 60.
- Tổng phải thu còn 110; tiền gửi là 60.

Giao dịch thu thử là giao dịch test sau snapshot. Loại nó khỏi biên bản số dư lúc chốt 20:00 ngày 30/09/2026. Ghi rõ môi trường/bản sao, test document ID và cách reset sau test. Không cộng giao dịch này vào số dư nguồn ban đầu hoặc dùng nó để làm thay đổi kết quả nghiệm thu migration.

## 21. Đồng hồ diễn tập và quyết định rollback của CD-09

### 21.1. Lịch diễn tập

| Giờ Việt Nam | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

### 21.2. Tính mốc quyết định cuối

Quay lui cần:

- 45 phút khôi phục.
- 15 phút xác minh.
- 15 phút dự phòng.

Tổng cửa sổ cần giữ là 75 phút. Hạn hệ thống trở lại phục vụ là 00:00 ngày 01/10/2026, do đó:

**Mốc quyết định cuối = 00:00 − 75 phút = 22:45 ngày 30/09/2026.**

Nếu tiếp tục theo ước lượng ban đầu, R2 chỉ được xác nhận lúc 23:10. Khi đó không còn đủ cửa sổ dự phòng để khôi phục theo kế hoạch. Trưởng vận hành báo không còn đủ thời gian; chủ nghiệp vụ không ký số liệu R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10.

Quyết định này dựa trên cả chất lượng dữ liệu lẫn khả năng phục hồi. Một kế hoạch sửa có vẻ khả thi về kỹ thuật vẫn không đủ điều kiện nếu không còn thời gian kiểm chứng và khôi phục an toàn.

### 21.3. Lần diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Chỉ được phê duyệt khi đồng thời xác nhận:

- Số dư và control total đạt.
- Phân quyền đúng và không có quyền tạm chưa thu hồi.
- Kết nối, batch và interface hoạt động.
- Khả năng phục hồi được xác nhận.
- Nhân sự trực và đầu mối escalation sẵn sàng.

Đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55** phải được nhập đúng một lần trên hệ thống được chọn, sau khi mở giao dịch. Không cộng OFF-09 vào ảnh chốt 20:00. Ghi ID, thời điểm, hệ thống được chọn, người nhập và kết quả đối soát; kiểm tra không tồn tại cùng đơn trên hệ thống còn lại.

## 22. Bàn giao và sign-off trong CD-09

Các xác nhận được phân chia:

| Người ký | Phạm vi xác nhận |
|---|---|
| Trưởng tài chính | Đối chiếu công nợ và sổ cái |
| Trưởng kho | Số lượng và giá trị tồn kho |
| Trưởng vận hành | Thời gian, kết nối và khả năng phục hồi |
| Ban chỉ đạo | Quyết định cuối cùng về tiếp tục, hoãn hoặc mở lại |

Hồ sơ phải lưu:

- Mã lượt chạy, thời điểm và môi trường.
- Khóa sai và khóa đúng, bao gồm mapping R1 và R2.
- Báo cáo chênh lệch trước và sau.
- Số dòng, số lượng, số tiền và phân bổ theo đơn vị tổ chức.
- Người thực hiện, người kiểm tra và người phê duyệt.
- Quyết định của ban chỉ đạo và căn cứ thời gian.
- Trạng thái OFF-09, tác vụ nền, giao diện và số dư sau khi mở lại.

Phân biệt ba loại bằng chứng:

1. **Biên bản quyết định dự án:** go/no-go/hoãn, người quyết định và thời điểm.
2. **Nhật ký kỹ thuật:** batch, log, error, restore, interface và trạng thái môi trường.
3. **Xác nhận nghiệp vụ:** công nợ, sổ cái, tồn kho, tài sản và các đối tượng đã được đối soát.

Không dùng một loại tài liệu thay thế hai loại còn lại.

## 23. Checklist nghiệm thu control total và đối soát

1. **Cutoff được xác nhận:** ngày giờ, timezone, hệ thống, phạm vi và snapshot.
2. **Grain được thống nhất:** cấp bản ghi, đối tượng, chứng từ và tổng nhóm.
3. **Count control đạt:** source key, target key, record count, duplicate và reject được giải thích.
4. **Quantity control đạt:** UoM, conversion, plant, kho, lô/serial và stock status khớp.
5. **Monetary control đạt:** currency, debit/credit, gross/net, opening/closing và rounding rõ.
6. **Organizational control đạt:** pháp nhân, ledger, plant, cost center, profit center và partner đúng.
7. **Open item khớp từng khoản:** đối tác, chứng từ, due date, account, currency và amount.
8. **Không double count:** open item/subledger và summary balance được xử lý đúng phương án.
9. **Inventory và FA khớp:** quantity/value; gross/accumulated depreciation/net book value.
10. **Bank khớp sao kê:** tài khoản, currency, cutoff và giao dịch treo.
11. **Exception được quản lý:** owner, severity, root cause, approval, retest và closure.
12. **Rerun an toàn:** giữ log lượt lỗi, reset/đảo hợp lệ, không nạp chồng.
13. **Post-cutoff được tách:** offline transaction có ID, chỉ nhập một lần và không sửa snapshot.
14. **Rollback window được bảo vệ:** có mốc quyết định, thời gian restore, verify và buffer.
15. **Sign-off đủ vai trò:** tài chính, kho, vận hành, data owner và ban chỉ đạo.
16. **Hồ sơ bàn giao đầy đủ:** control sheet, source-target mapping, log, quyết định và theo dõi sau mở.

Control total chỉ có giá trị khi tổng được tính trên cùng phạm vi và có thể truy ngược tới từng đối tượng. Số dòng, số lượng, số tiền và đơn vị tổ chức phải được kiểm tra đồng thời; một tổng toàn cục cân bằng không thể bù cho một khóa khách hàng bị hoán đổi, một kho bị gán sai hoặc một tài sản bị ghi trùng. Khi kết hợp snapshot cutoff, crosswalk, control sheet, exception register, retest và sign-off, đội triển khai có thể chứng minh dữ liệu đã chuyển đúng và đưa ra quyết định cutover dựa trên bằng chứng.
